"""
Publishing router for multi-platform content publishing
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import logging
from agents.PublishingAgent import PublishingAgent
from utils.AuthUtils import AuthUtils
from utils.RedisManager import RedisManager

publishing_router = APIRouter()
security = HTTPBearer()
logger = logging.getLogger(__name__)

# Initialize services
publishing_agent = PublishingAgent()
redis_manager = RedisManager()


class PublishRequest(BaseModel):
    content_id: int
    platforms: List[str]
    settings: Optional[Dict[str, Any]] = None


class CredentialRequest(BaseModel):
    platform: str
    credentials: Dict[str, Any]
    settings: Optional[Dict[str, Any]] = None


def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Verify JWT token and return user_id"""
    token = credentials.credentials

    # Check if token is blacklisted
    if redis_manager.is_token_blacklisted(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked"
        )

    # Verify and decode token
    payload = AuthUtils.verify_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )

    return payload.get("user_id")


@publishing_router.post("/publish")
async def publish_content(
    data: PublishRequest,
    user_id: int = Depends(verify_token)
):
    """
    Publish content to multiple platforms.

    Args:
        content_id: ID of content to publish
        platforms: List of platforms (e.g., ["wordpress", "medium"])
        settings: Optional platform-specific settings

    Returns:
        Publishing results for each platform
    """
    try:
        logger.info(f"Publishing content {data.content_id} for user {user_id}")

        # Validate platforms
        if not data.platforms:
            raise HTTPException(
                status_code=400,
                detail="At least one platform must be specified"
            )

        # Publish to platforms
        result = await publishing_agent.publish(
            content_id=data.content_id,
            user_id=user_id,
            platforms=data.platforms,
            settings=data.settings
        )

        if not result.get("success"):
            error = result.get("error", "UNKNOWN_ERROR")
            message = result.get("message", "Publishing failed")

            # Map errors to HTTP status codes
            status_code_map = {
                "INVALID_PLATFORM": 400,
                "NOT_FOUND": 404,
                "FORBIDDEN": 403,
                "NO_CREDENTIALS": 400,
                "CREDENTIALS_ERROR": 500,
                "PUBLISHING_ERROR": 500
            }

            raise HTTPException(
                status_code=status_code_map.get(error, 500),
                detail=message
            )

        # Return results
        success_count = result.get("summary", {}).get("successful", 0)
        
        # Send notification if at least one platform succeeded
        if success_count > 0:
            try:
                from utils.NotificationHelper import send_content_notification
                from services.ContentService import ContentService
                
                content_service = ContentService()
                content = content_service.get_content_by_id(data.content_id)
                content_title = content.get("title", "Untitled") if content else "Untitled"
                
                await send_content_notification(
                    user_id=user_id,
                    content_id=data.content_id,
                    content_title=content_title,
                    action="published"
                )
            except Exception as e:
                logger.error(f"Failed to send notification: {e}")
        
        return {
            "message": "Publishing completed",
            "results": result.get("results"),
            "summary": result.get("summary")
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Publishing error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to publish content"
        )


@publishing_router.get("/history")
async def get_publishing_history(
    content_id: Optional[int] = None,
    limit: int = 20,
    user_id: int = Depends(verify_token)
):
    """
    Get publishing history for user.

    Args:
        content_id: Optional content ID to filter
        limit: Max results to return

    Returns:
        Publishing history
    """
    try:
        result = await publishing_agent.get_publishing_history(
            user_id=user_id,
            content_id=content_id,
            limit=limit
        )

        if not result.get("success"):
            raise HTTPException(
                status_code=500,
                detail=result.get("message", "Failed to get history")
            )

        return {
            "history": result.get("history"),
            "total": result.get("total")
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get history error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve publishing history"
        )


@publishing_router.get("/platforms")
async def get_supported_platforms(user_id: int = Depends(verify_token)):
    """
    Get list of supported publishing platforms.

    Returns:
        List of supported platforms
    """
    return {
        "platforms": publishing_agent.get_supported_platforms(),
        "total": len(publishing_agent.get_supported_platforms())
    }


@publishing_router.post("/credentials")
async def save_platform_credentials(
    data: CredentialRequest,
    user_id: int = Depends(verify_token)
):
    """
    Save platform credentials for user.

    Args:
        platform: Platform name (wordpress, twitter, etc.)
        credentials: Platform credentials
        settings: Optional platform settings

    Returns:
        Success message
    """
    try:
        import json
        from utils.DbManager import DbManager

        db = DbManager()

        # Check if credentials already exist
        check_query = """
            SELECT id FROM platform_connections
            WHERE user_id = %s AND platform = %s
        """
        existing = db.execute_query(check_query, (user_id, data.platform))

        if existing:
            # Update existing credentials
            update_query = """
                UPDATE platform_connections
                SET credentials = %s, settings = %s, updated_at = NOW()
                WHERE user_id = %s AND platform = %s
            """
            db.execute_query(
                update_query,
                (
                    json.dumps(data.credentials),
                    json.dumps(data.settings or {}),
                    user_id,
                    data.platform
                )
            )
            message = f"Updated {data.platform} credentials"
        else:
            # Insert new credentials
            insert_query = """
                INSERT INTO platform_connections
                (user_id, platform, credentials, settings, is_active)
                VALUES (%s, %s, %s, %s, TRUE)
            """
            db.execute_query(
                insert_query,
                (
                    user_id,
                    data.platform,
                    json.dumps(data.credentials),
                    json.dumps(data.settings or {})
                )
            )
            message = f"Saved {data.platform} credentials"

        logger.info(f"{message} for user {user_id}")

        return {
            "message": message,
            "platform": data.platform
        }

    except Exception as e:
        logger.error(f"Save credentials error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to save platform credentials"
        )


@publishing_router.get("/credentials")
async def get_user_credentials(user_id: int = Depends(verify_token)):
    """
    Get list of configured platforms for user.

    Returns:
        List of platforms with credentials configured
    """
    try:
        from utils.DbManager import DbManager

        db = DbManager()

        query = """
            SELECT platform, is_active, created_at, updated_at
            FROM platform_connections
            WHERE user_id = %s
            ORDER BY platform
        """

        results = db.execute_query(query, (user_id,))

        platforms = []
        for row in results:
            platforms.append({
                "platform": row.get("platform"),
                "is_active": row.get("is_active"),
                "configured_at": row.get("created_at"),
                "updated_at": row.get("updated_at")
            })

        return {
            "platforms": platforms,
            "total": len(platforms)
        }

    except Exception as e:
        logger.error(f"Get credentials error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get platform credentials"
        )


@publishing_router.delete("/credentials/{platform}")
async def delete_platform_credentials(
    platform: str,
    user_id: int = Depends(verify_token)
):
    """
    Delete platform credentials.

    Args:
        platform: Platform name

    Returns:
        Success message
    """
    try:
        from utils.DbManager import DbManager

        db = DbManager()

        # Soft delete - set is_active to FALSE
        query = """
            UPDATE platform_connections
            SET is_active = FALSE, updated_at = NOW()
            WHERE user_id = %s AND platform = %s
        """

        db.execute_query(query, (user_id, platform))

        logger.info(f"Deleted {platform} credentials for user {user_id}")

        return {
            "message": f"Deleted {platform} credentials",
            "platform": platform
        }

    except Exception as e:
        logger.error(f"Delete credentials error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to delete platform credentials"
        )


@publishing_router.post("/test/{platform}")
async def test_platform_connection(
    platform: str,
    user_id: int = Depends(verify_token)
):
    """
    Test platform credentials by attempting a connection.

    Args:
        platform: Platform name

    Returns:
        Test result
    """
    try:
        # Get credentials
        creds = await publishing_agent._get_platform_credentials(user_id, platform)

        if not creds:
            raise HTTPException(
                status_code=404,
                detail=f"No credentials found for {platform}"
            )

        # Test connection based on platform
        if platform == "wordpress":
            from services.WordpressClient import WordPressClient

            wp_client = WordPressClient(
                site_url=creds.get("site_url"),
                username=creds.get("username"),
                password=creds.get("password")
            )

            # Try to get site info
            test_result = await wp_client.test_connection()

            if test_result.get("success"):
                return {
                    "message": "Connection successful",
                    "platform": platform,
                    "details": test_result.get("details")
                }
            else:
                # Send platform issue notification
                try:
                    from utils.NotificationHelper import send_platform_notification
                    await send_platform_notification(
                        user_id=user_id,
                        platform=platform,
                        issue=test_result.get('message', 'Connection test failed')
                    )
                except Exception as e:
                    logger.error(f"Failed to send notification: {e}")
                
                raise HTTPException(
                    status_code=400,
                    detail=f"Connection failed: {test_result.get('message')}"
                )

        else:
            return {
                "message": f"Connection test not implemented for {platform}",
                "platform": platform
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Test connection error: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to test {platform} connection"
        )


# Scheduled publishing endpoints


class ScheduleRequest(BaseModel):
    content_id: int
    platforms: List[str]
    scheduled_time: str  # ISO format datetime
    settings: Optional[Dict[str, Any]] = None


class UpdateScheduleRequest(BaseModel):
    scheduled_time: Optional[str] = None
    platforms: Optional[List[str]] = None
    settings: Optional[Dict[str, Any]] = None
    status: Optional[str] = None


@publishing_router.post("/schedule")
async def schedule_publication(
    data: ScheduleRequest,
    user_id: int = Depends(verify_token)
):
    """
    Schedule content for future publishing.

    Args:
        content_id: ID of content to publish
        platforms: List of platforms to publish to
        scheduled_time: When to publish (ISO format datetime)
        settings: Optional platform-specific settings

    Returns:
        Schedule ID and confirmation
    """
    try:
        from datetime import datetime
        from utils.DbManager import DbManager
        import json

        logger.info(f"Scheduling publication for content {data.content_id}")

        # Validate scheduled time
        try:
            scheduled_dt = datetime.fromisoformat(data.scheduled_time.replace('Z', '+00:00'))
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="Invalid datetime format. Use ISO format (e.g., 2024-12-31T10:00:00Z)"
            )

        # Check if scheduled time is in the future
        if scheduled_dt <= datetime.utcnow():
            raise HTTPException(
                status_code=400,
                detail="Scheduled time must be in the future"
            )

        # Validate platforms
        if not data.platforms:
            raise HTTPException(
                status_code=400,
                detail="At least one platform must be specified"
            )

        # Verify content exists and belongs to user
        from services.ContentService import ContentService
        content_service = ContentService()
        content = content_service.get_content_by_id(data.content_id)

        if not content:
            raise HTTPException(
                status_code=404,
                detail="Content not found"
            )

        if content.get("user_id") != user_id:
            raise HTTPException(
                status_code=403,
                detail="Access denied to this content"
            )

        # Create scheduled publication
        db = DbManager()
        insert_query = """
            INSERT INTO scheduled_publications
            (user_id, content_id, platforms, scheduled_time, settings, status)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id
        """

        result = db.execute_query(
            insert_query,
            (
                user_id,
                data.content_id,
                json.dumps(data.platforms),
                scheduled_dt,
                json.dumps(data.settings or {}),
                "scheduled"
            )
        )

        schedule_id = result[0].get("id")

        logger.info(f"Scheduled publication {schedule_id} for {scheduled_dt}")

        return {
            "message": "Publication scheduled successfully",
            "schedule_id": schedule_id,
            "content_id": data.content_id,
            "platforms": data.platforms,
            "scheduled_time": scheduled_dt.isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Schedule publication error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to schedule publication"
        )


@publishing_router.get("/scheduled")
async def get_scheduled_publications(
    status_filter: Optional[str] = None,
    limit: int = 20,
    user_id: int = Depends(verify_token)
):
    """
    Get scheduled publications for user.

    Args:
        status_filter: Filter by status (scheduled, published, cancelled, failed)
        limit: Max results to return

    Returns:
        List of scheduled publications
    """
    try:
        from utils.DbManager import DbManager
        import json

        db = DbManager()

        if status_filter:
            query = """
                SELECT sp.*, c.title as content_title
                FROM scheduled_publications sp
                LEFT JOIN content c ON sp.content_id = c.id
                WHERE sp.user_id = %s AND sp.status = %s
                ORDER BY sp.scheduled_time DESC
                LIMIT %s
            """
            params = (user_id, status_filter, limit)
        else:
            query = """
                SELECT sp.*, c.title as content_title
                FROM scheduled_publications sp
                LEFT JOIN content c ON sp.content_id = c.id
                WHERE sp.user_id = %s
                ORDER BY sp.scheduled_time DESC
                LIMIT %s
            """
            params = (user_id, limit)

        results = db.execute_query(query, params)

        scheduled = []
        for row in results:
            scheduled.append({
                "id": row.get("id"),
                "content_id": row.get("content_id"),
                "content_title": row.get("content_title"),
                "platforms": json.loads(row.get("platforms", "[]")),
                "scheduled_time": row.get("scheduled_time"),
                "status": row.get("status"),
                "settings": json.loads(row.get("settings", "{}")),
                "created_at": row.get("created_at"),
                "published_at": row.get("published_at")
            })

        return {
            "scheduled": scheduled,
            "total": len(scheduled)
        }

    except Exception as e:
        logger.error(f"Get scheduled publications error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get scheduled publications"
        )


@publishing_router.put("/scheduled/{schedule_id}")
async def update_scheduled_publication(
    schedule_id: int,
    data: UpdateScheduleRequest,
    user_id: int = Depends(verify_token)
):
    """
    Update a scheduled publication.

    Args:
        schedule_id: Schedule ID
        scheduled_time: New scheduled time (optional)
        platforms: New platforms list (optional)
        settings: New settings (optional)
        status: New status (optional)

    Returns:
        Updated schedule info
    """
    try:
        from datetime import datetime
        from utils.DbManager import DbManager
        import json

        db = DbManager()

        # Verify schedule exists and belongs to user
        check_query = """
            SELECT id, status FROM scheduled_publications
            WHERE id = %s AND user_id = %s
        """
        existing = db.execute_query(check_query, (schedule_id, user_id))

        if not existing:
            raise HTTPException(
                status_code=404,
                detail="Scheduled publication not found"
            )

        current_status = existing[0].get("status")

        # Cannot update published or cancelled schedules
        if current_status in ["published", "cancelled"]:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot update {current_status} publication"
            )

        # Build update query dynamically
        updates = []
        params = []

        if data.scheduled_time:
            try:
                scheduled_dt = datetime.fromisoformat(data.scheduled_time.replace('Z', '+00:00'))
                if scheduled_dt <= datetime.utcnow():
                    raise HTTPException(
                        status_code=400,
                        detail="Scheduled time must be in the future"
                    )
                updates.append("scheduled_time = %s")
                params.append(scheduled_dt)
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid datetime format"
                )

        if data.platforms:
            updates.append("platforms = %s")
            params.append(json.dumps(data.platforms))

        if data.settings is not None:
            updates.append("settings = %s")
            params.append(json.dumps(data.settings))

        if data.status:
            if data.status not in ["scheduled", "cancelled"]:
                raise HTTPException(
                    status_code=400,
                    detail="Status must be 'scheduled' or 'cancelled'"
                )
            updates.append("status = %s")
            params.append(data.status)

        if not updates:
            raise HTTPException(
                status_code=400,
                detail="No updates provided"
            )

        # Add updated_at and WHERE clause
        updates.append("updated_at = NOW()")
        params.extend([schedule_id, user_id])

        update_query = f"""
            UPDATE scheduled_publications
            SET {', '.join(updates)}
            WHERE id = %s AND user_id = %s
            RETURNING id, scheduled_time, platforms, status
        """

        result = db.execute_query(update_query, tuple(params))

        logger.info(f"Updated scheduled publication {schedule_id}")

        updated = result[0]
        return {
            "message": "Scheduled publication updated",
            "schedule_id": updated.get("id"),
            "scheduled_time": updated.get("scheduled_time"),
            "platforms": json.loads(updated.get("platforms", "[]")),
            "status": updated.get("status")
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Update scheduled publication error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to update scheduled publication"
        )


@publishing_router.delete("/scheduled/{schedule_id}")
async def cancel_scheduled_publication(
    schedule_id: int,
    user_id: int = Depends(verify_token)
):
    """
    Cancel a scheduled publication.

    Args:
        schedule_id: Schedule ID

    Returns:
        Cancellation confirmation
    """
    try:
        from utils.DbManager import DbManager

        db = DbManager()

        # Verify schedule exists and belongs to user
        check_query = """
            SELECT id, status FROM scheduled_publications
            WHERE id = %s AND user_id = %s
        """
        existing = db.execute_query(check_query, (schedule_id, user_id))

        if not existing:
            raise HTTPException(
                status_code=404,
                detail="Scheduled publication not found"
            )

        current_status = existing[0].get("status")

        # Can only cancel scheduled publications
        if current_status != "scheduled":
            raise HTTPException(
                status_code=400,
                detail=f"Cannot cancel {current_status} publication"
            )

        # Update status to cancelled
        update_query = """
            UPDATE scheduled_publications
            SET status = %s, updated_at = NOW()
            WHERE id = %s AND user_id = %s
        """

        db.execute_query(update_query, ("cancelled", schedule_id, user_id))

        logger.info(f"Cancelled scheduled publication {schedule_id}")

        return {
            "message": "Scheduled publication cancelled",
            "schedule_id": schedule_id
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Cancel scheduled publication error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to cancel scheduled publication"
        )


@publishing_router.post("/scheduled/run-now")
async def run_scheduler_now(user_id: int = Depends(verify_token)):
    """
    Manually trigger the scheduler to check and publish due scheduled publications.

    This is useful for testing or manually triggering scheduled publications
    without waiting for the automatic scheduler cycle.

    Returns:
        Number of publications processed
    """
    try:
        from services.SchedulerService import get_scheduler

        scheduler = get_scheduler()
        processed_count = await scheduler.run_once()

        logger.info(f"Manual scheduler run completed: {processed_count} publications processed")

        return {
            "message": "Scheduler run completed",
            "processed": processed_count
        }

    except Exception as e:
        logger.error(f"Manual scheduler run error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to run scheduler"
        )


@publishing_router.post("/retry")
async def retry_failed_publication(
    data: PublishRequest,
    user_id: int = Depends(verify_token)
):
    """
    Retry a failed publication.

    Args:
        content_id: Content ID
        platforms: Platforms to retry

    Returns:
        Retry results
    """
    try:
        logger.info(f"Retrying publication for content {data.content_id}")

        # Just call publish again - it's idempotent
        result = await publishing_agent.publish(
            content_id=data.content_id,
            user_id=user_id,
            platforms=data.platforms,
            settings=data.settings
        )

        if not result.get("success"):
            raise HTTPException(
                status_code=500,
                detail=result.get("message", "Retry failed")
            )

        return {
            "message": "Retry completed",
            "results": result.get("results"),
            "summary": result.get("summary")
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Retry error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to retry publication"
        )
