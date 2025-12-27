"""
Analytics router - Content analytics and statistics
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import logging
from utils.DbManager import DbManager
from utils.AuthUtils import AuthUtils
from utils.RedisManager import RedisManager
from services.ContentService import ContentService
from services.AnalyticsService import AnalyticsService

analytics_router = APIRouter()
security = HTTPBearer()
logger = logging.getLogger(__name__)

redis_manager = RedisManager()


def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Verify JWT token and return user_id"""
    token = credentials.credentials

    if redis_manager.is_token_blacklisted(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked"
        )

    payload = AuthUtils.verify_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )

    return payload.get("user_id")


@analytics_router.get("/overview")
async def get_analytics_overview(user_id: int = Depends(verify_token)):
    """
    Overall analytics for user

    Returns comprehensive statistics including content counts, publishing stats,
    and workflow metrics
    """
    try:
        db = DbManager()
        content_service = ContentService()

        content_stats = content_service.get_content_stats(user_id)

        workflow_query = """
            SELECT
                COUNT(*) as total_workflows,
                COUNT(*) FILTER (WHERE status = 'completed') as completed_workflows,
                COUNT(*) FILTER (WHERE status = 'failed') as failed_workflows,
                COUNT(*) FILTER (WHERE status = 'running') as running_workflows
            FROM workflows
            WHERE user_id = %s
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(workflow_query, (user_id,))
                workflow_stats = cursor.fetchone()

        publishing_query = """
            SELECT
                COUNT(*) as total_publications,
                COUNT(DISTINCT platform) as platforms_used,
                COUNT(*) FILTER (WHERE status = 'success') as successful_publications,
                COUNT(*) FILTER (WHERE status = 'failed') as failed_publications
            FROM publishing_history
            WHERE user_id = %s
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(publishing_query, (user_id,))
                publishing_stats = cursor.fetchone()

        content_type_query = """
            SELECT
                content_type,
                COUNT(*) as count
            FROM content
            WHERE user_id = %s
            GROUP BY content_type
            ORDER BY count DESC
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(content_type_query, (user_id,))
                content_types = cursor.fetchall()

        content_by_type = {}
        for row in content_types:
            content_by_type[row.get("content_type")] = row.get("count")

        return {
            "success": True,
            "stats": {
                "content": {
                    "total": content_stats.get("total", 0),
                    "drafts": content_stats.get("drafts", 0),
                    "published": content_stats.get("published", 0),
                    "scheduled": content_stats.get("scheduled", 0),
                    "by_type": content_by_type
                },
                "workflows": {
                    "total": workflow_stats.get("total_workflows", 0),
                    "completed": workflow_stats.get("completed_workflows", 0),
                    "failed": workflow_stats.get("failed_workflows", 0),
                    "running": workflow_stats.get("running_workflows", 0)
                },
                "publishing": {
                    "total_publications": publishing_stats.get("total_publications", 0),
                    "platforms_used": publishing_stats.get("platforms_used", 0),
                    "successful": publishing_stats.get("successful_publications", 0),
                    "failed": publishing_stats.get("failed_publications", 0)
                }
            }
        }

    except Exception as e:
        logger.error(f"Get analytics overview error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get analytics overview"
        )


@analytics_router.get("/content/{content_id}")
async def get_content_analytics(
    content_id: int,
    user_id: int = Depends(verify_token)
):
    """
    Analytics for specific content

    Returns publishing history and engagement metrics for a specific content item
    """
    try:
        db = DbManager()
        content_service = ContentService()

        content = content_service.get_content_by_id(content_id)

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

        publishing_history_query = """
            SELECT
                platform,
                status,
                url,
                published_at,
                error_message,
                metadata
            FROM publishing_history
            WHERE content_id = %s AND user_id = %s
            ORDER BY published_at DESC
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(publishing_history_query, (content_id, user_id))
                history = cursor.fetchall()

        publishing_data = []
        for row in history:
            publishing_data.append({
                "platform": row.get("platform"),
                "status": row.get("status"),
                "url": row.get("url"),
                "published_at": str(row.get("published_at", "")),
                "error_message": row.get("error_message"),
                "metadata": row.get("metadata")
            })

        scheduled_query = """
            SELECT
                platforms,
                scheduled_time,
                status
            FROM scheduled_publications
            WHERE content_id = %s AND user_id = %s
            ORDER BY scheduled_time DESC
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(scheduled_query, (content_id, user_id))
                scheduled = cursor.fetchall()

        scheduled_data = []
        for row in scheduled:
            platforms = row.get("platforms", [])
            scheduled_data.append({
                "platforms": platforms if isinstance(platforms, list) else [],
                "scheduled_time": str(row.get("scheduled_time", "")),
                "status": row.get("status")
            })

        return {
            "success": True,
            "content_id": content_id,
            "title": content.get("title"),
            "content_type": content.get("content_type"),
            "status": content.get("status"),
            "created_at": str(content.get("created_at", "")),
            "analytics": {
                "views": 0,
                "clicks": 0,
                "shares": 0,
                "note": "Platform analytics integration not implemented"
            },
            "publishing_history": publishing_data,
            "scheduled_publications": scheduled_data,
            "metrics": {
                "total_published": len([p for p in publishing_data if p["status"] == "success"]),
                "platforms_published": len(set([p["platform"] for p in publishing_data if p["status"] == "success"])),
                "total_scheduled": len([s for s in scheduled_data if s["status"] == "scheduled"])
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get content analytics error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get content analytics"
        )


@analytics_router.get("/platforms")
async def get_platform_analytics(user_id: int = Depends(verify_token)):
    """
    Compare performance across platforms

    Returns publishing statistics for each platform
    """
    try:
        db = DbManager()

        platform_stats_query = """
            SELECT
                platform,
                COUNT(*) as total_publications,
                COUNT(*) FILTER (WHERE status = 'success') as successful,
                COUNT(*) FILTER (WHERE status = 'failed') as failed,
                MAX(published_at) as last_published
            FROM publishing_history
            WHERE user_id = %s
            GROUP BY platform
            ORDER BY total_publications DESC
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(platform_stats_query, (user_id,))
                results = cursor.fetchall()

        platforms = {}
        for row in results:
            platform_name = row.get("platform")
            platforms[platform_name] = {
                "total_publications": row.get("total_publications", 0),
                "successful": row.get("successful", 0),
                "failed": row.get("failed", 0),
                "last_published": str(row.get("last_published", "")) if row.get("last_published") else None,
                "success_rate": round((row.get("successful", 0) / row.get("total_publications", 1)) * 100, 2) if row.get("total_publications", 0) > 0 else 0
            }

        scheduled_by_platform_query = """
            SELECT
                platform,
                COUNT(*) as scheduled_count
            FROM (
                SELECT jsonb_array_elements_text(platforms) as platform
                FROM scheduled_publications
                WHERE user_id = %s AND status = 'scheduled'
            ) AS platform_list
            GROUP BY platform
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(scheduled_by_platform_query, (user_id,))
                scheduled_results = cursor.fetchall()

        for row in scheduled_results:
            platform_name = row.get("platform")
            if platform_name not in platforms:
                platforms[platform_name] = {
                    "total_publications": 0,
                    "successful": 0,
                    "failed": 0,
                    "last_published": None,
                    "success_rate": 0
                }
            platforms[platform_name]["scheduled"] = row.get("scheduled_count", 0)

        return {
            "success": True,
            "platforms": platforms,
            "note": "Platform-specific analytics (views, impressions) not implemented"
        }

    except Exception as e:
        logger.error(f"Get platform analytics error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get platform analytics"
        )


@analytics_router.get("/workflows")
async def get_workflow_analytics(
    limit: int = 20,
    user_id: int = Depends(verify_token)
):
    """
    Get workflow analytics

    Returns workflow statistics and recent workflow history
    """
    try:
        db = DbManager()

        recent_workflows_query = """
            SELECT
                workflow_id,
                topic,
                status,
                current_stage,
                completed_stages,
                failed_stages,
                started_at,
                completed_at,
                EXTRACT(EPOCH FROM (completed_at - started_at)) as duration_seconds
            FROM workflows
            WHERE user_id = %s
            ORDER BY started_at DESC
            LIMIT %s
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(recent_workflows_query, (user_id, limit))
                workflows = cursor.fetchall()

        workflow_list = []
        for row in workflows:
            duration = row.get("duration_seconds")
            completed_stages = row.get("completed_stages", [])
            failed_stages = row.get("failed_stages", [])

            workflow_list.append({
                "workflow_id": row.get("workflow_id"),
                "topic": row.get("topic"),
                "status": row.get("status"),
                "current_stage": row.get("current_stage"),
                "completed_stages": completed_stages if isinstance(completed_stages, list) else [],
                "failed_stages": failed_stages if isinstance(failed_stages, list) else [],
                "started_at": str(row.get("started_at", "")),
                "completed_at": str(row.get("completed_at", "")) if row.get("completed_at") else None,
                "duration_minutes": round(duration / 60, 2) if duration else None
            })

        stage_stats_query = """
            SELECT
                jsonb_array_elements_text(completed_stages) as stage,
                COUNT(*) as completion_count
            FROM workflows
            WHERE user_id = %s AND status = 'completed'
            GROUP BY stage
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(stage_stats_query, (user_id,))
                stage_results = cursor.fetchall()

        stage_stats = {}
        for row in stage_results:
            stage_stats[row.get("stage")] = row.get("completion_count", 0)

        avg_duration_query = """
            SELECT
                AVG(EXTRACT(EPOCH FROM (completed_at - started_at))) as avg_duration_seconds
            FROM workflows
            WHERE user_id = %s AND status = 'completed'
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(avg_duration_query, (user_id,))
                avg_result = cursor.fetchone()

        avg_duration_seconds = avg_result.get("avg_duration_seconds", 0)
        avg_duration_minutes = round(avg_duration_seconds / 60, 2) if avg_duration_seconds else 0

        return {
            "success": True,
            "workflows": workflow_list,
            "statistics": {
                "total_workflows": len(workflow_list),
                "stage_completions": stage_stats,
                "average_duration_minutes": avg_duration_minutes
            }
        }

    except Exception as e:
        logger.error(f"Get workflow analytics error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get workflow analytics"
        )


@analytics_router.get("/recent-activity")
async def get_recent_activity(
    limit: int = 10,
    user_id: int = Depends(verify_token)
):
    """
    Get recent user activity

    Returns recent content creation, publishing, and workflow activities
    """
    try:
        db = DbManager()

        recent_content_query = """
            SELECT
                id,
                title,
                content_type,
                status,
                created_at
            FROM content
            WHERE user_id = %s
            ORDER BY created_at DESC
            LIMIT %s
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(recent_content_query, (user_id, limit))
                recent_content = cursor.fetchall()

        recent_publishing_query = """
            SELECT
                ph.platform,
                ph.status,
                ph.published_at,
                c.title as content_title
            FROM publishing_history ph
            LEFT JOIN content c ON ph.content_id = c.id
            WHERE ph.user_id = %s
            ORDER BY ph.published_at DESC
            LIMIT %s
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(recent_publishing_query, (user_id, limit))
                recent_publishing = cursor.fetchall()

        content_activities = []
        for row in recent_content:
            content_activities.append({
                "type": "content_created",
                "content_id": row.get("id"),
                "title": row.get("title"),
                "content_type": row.get("content_type"),
                "status": row.get("status"),
                "timestamp": str(row.get("created_at", ""))
            })

        publishing_activities = []
        for row in recent_publishing:
            publishing_activities.append({
                "type": "content_published",
                "platform": row.get("platform"),
                "content_title": row.get("content_title"),
                "status": row.get("status"),
                "timestamp": str(row.get("published_at", ""))
            })

        all_activities = content_activities + publishing_activities
        all_activities.sort(key=lambda x: x["timestamp"], reverse=True)
        all_activities = all_activities[:limit]

        return {
            "success": True,
            "activities": all_activities,
            "total": len(all_activities)
        }

    except Exception as e:
        logger.error(f"Get recent activity error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get recent activity"
        )


@analytics_router.get("/time-series")
async def get_time_series(
    metric: str = Query("views", description="Metric type: views, engagement, tasks, cost"),
    days: int = Query(30, ge=1, le=365, description="Number of days (1-365)"),
    user_id: int = Depends(verify_token)
):
    """
    Get time-series analytics data for specified metric.
    
    Query Parameters:
    - metric: Type of metric (views, engagement, tasks, cost)
    - days: Number of days to retrieve (default: 30, max: 365)
    
    Returns:
    - data: Array of daily data points
    - metric: Metric type
    - days: Number of days
    - total_data_points: Count of data points
    """
    try:
        analytics_service = AnalyticsService()
        result = analytics_service.get_time_series_data(
            user_id=user_id,
            metric=metric,
            days=days
        )
        
        logger.info(f"Retrieved {metric} time-series for user {user_id} ({days} days)")
        return result

    except Exception as e:
        logger.error(f"Error getting time-series: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@analytics_router.get("/content-types")
async def get_content_type_analytics(user_id: int = Depends(verify_token)):
    """
    Get content type distribution analytics.
    
    Returns breakdown of content by type with counts and percentages.
    """
    try:
        db = DbManager()
        
        # Get total content count
        total_query = """
            SELECT COUNT(*) as total
            FROM content
            WHERE user_id = %s
        """
        
        total_result = db.execute_query(total_query, (user_id,), dict_cursor=True)
        total = total_result[0].get('total', 0) if total_result else 0
        
        if total == 0:
            return {
                "success": True,
                "content_types": []
            }
        
        # Get content type distribution
        query = """
            SELECT 
                content_type as type,
                COUNT(*) as count
            FROM content
            WHERE user_id = %s
            GROUP BY content_type
            ORDER BY count DESC
        """
        
        results = db.execute_query(query, (user_id,), dict_cursor=True)
        
        content_types = []
        for row in results:
            content_type = row.get('type', 'unknown')
            count = row.get('count', 0)
            percentage = round((count / total) * 100, 1)
            
            content_types.append({
                "type": content_type,
                "count": count,
                "percentage": percentage
            })
        
        logger.info(f"Retrieved content type analytics for user {user_id}")
        
        return {
            "success": True,
            "content_types": content_types,
            "total": total
        }
    
    except Exception as e:
        logger.error(f"Error getting content type analytics: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get content type analytics"
        )

