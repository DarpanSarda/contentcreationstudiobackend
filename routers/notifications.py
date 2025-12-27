"""
Notification routes - Notification history and preferences management
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from typing import Optional, Dict
import logging
import json
from utils.DbManager import DbManager
from utils.AuthUtils import AuthUtils
from utils.RedisManager import RedisManager

notifications_router = APIRouter()
security = HTTPBearer()
logger = logging.getLogger(__name__)

redis_manager = RedisManager()


class UpdatePreferencesRequest(BaseModel):
    preferences: Dict[str, bool]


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


# ==================== Notification History Routes ====================

@notifications_router.get("/")
async def get_notifications(
    user_id: int = Depends(verify_token),
    is_read: Optional[bool] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    """
    Get user's notification history.
    
    Query Parameters:
        is_read: Filter by read status (optional)
        limit: Maximum number of notifications to return (1-100)
        offset: Number of notifications to skip
    """
    try:
        db = DbManager()
        
        # Build query based on filters
        query = """
            SELECT id, title, body, type, url, is_read, created_at, read_at, data
            FROM user_notifications
            WHERE user_id = %s
        """
        params = [user_id]
        
        if is_read is not None:
            query += " AND is_read = %s"
            params.append(is_read)
        
        query += " ORDER BY created_at DESC LIMIT %s OFFSET %s"
        params.extend([limit, offset])
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, params)
                notifications = cursor.fetchall()
                
                # Get total count
                count_query = "SELECT COUNT(*) as total FROM user_notifications WHERE user_id = %s"
                count_params = [user_id]
                if is_read is not None:
                    count_query += " AND is_read = %s"
                    count_params.append(is_read)
                
                cursor.execute(count_query, count_params)
                total = cursor.fetchone()['total']
        
        return {
            "success": True,
            "notifications": notifications,
            "total": total
        }
    
    except Exception as e:
        logger.error(f"Get notifications error: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch notifications")


@notifications_router.get("/unread-count")
async def get_unread_count(user_id: int = Depends(verify_token)):
    """Get count of unread notifications"""
    try:
        db = DbManager()
        
        query = """
            SELECT COUNT(*) as count
            FROM user_notifications
            WHERE user_id = %s AND is_read = FALSE
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (user_id,))
                result = cursor.fetchone()
        
        return {
            "success": True,
            "unread_count": result['count']
        }
    
    except Exception as e:
        logger.error(f"Get unread count error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get unread count")


@notifications_router.put("/{notification_id}/read")
async def mark_notification_as_read(
    notification_id: int,
    user_id: int = Depends(verify_token)
):
    """Mark a notification as read"""
    try:
        db = DbManager()
        
        query = """
            UPDATE user_notifications
            SET is_read = TRUE, read_at = NOW()
            WHERE id = %s AND user_id = %s
            RETURNING id
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (notification_id, user_id))
                result = cursor.fetchone()
                conn.commit()
        
        if not result:
            raise HTTPException(status_code=404, detail="Notification not found")
        
        return {
            "success": True,
            "message": "Notification marked as read"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Mark as read error: {e}")
        raise HTTPException(status_code=500, detail="Failed to mark as read")


@notifications_router.put("/mark-all-read")
async def mark_all_as_read(user_id: int = Depends(verify_token)):
    """Mark all notifications as read"""
    try:
        db = DbManager()
        
        query = """
            UPDATE user_notifications
            SET is_read = TRUE, read_at = NOW()
            WHERE user_id = %s AND is_read = FALSE
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (user_id,))
                conn.commit()
        
        return {
            "success": True,
            "message": "All notifications marked as read"
        }
    
    except Exception as e:
        logger.error(f"Mark all as read error: {e}")
        raise HTTPException(status_code=500, detail="Failed to mark all as read")


@notifications_router.delete("/{notification_id}")
async def delete_notification(
    notification_id: int,
    user_id: int = Depends(verify_token)
):
    """Delete a notification"""
    try:
        db = DbManager()
        
        query = """
            DELETE FROM user_notifications
            WHERE id = %s AND user_id = %s
            RETURNING id
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (notification_id, user_id))
                result = cursor.fetchone()
                conn.commit()
        
        if not result:
            raise HTTPException(status_code=404, detail="Notification not found")
        
        return {
            "success": True,
            "message": "Notification deleted"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Delete notification error: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete notification")


@notifications_router.post("/test")
async def send_test_notification(
    user_id: int = Depends(verify_token)
):
    """
    Send test notification to user via WebSocket.
    
    Tests the notification system by sending a test notification.
    """
    try:
        from utils.NotificationHelper import send_user_notification
        
        # Send test notification
        notification_id = await send_user_notification(
            user_id=user_id,
            title="Test Notification",
            body="This is a test notification from Content Creation Studio!",
            notification_type="system_update",
            url="/dashboard",
            check_preferences=False  # Always send test notifications
        )
        
        return {
            "success": True,
            "message": "Test notification sent",
            "notification_id": notification_id
        }
    
    except Exception as e:
        logger.error(f"Send test notification error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to send test notification"
        )


# ==================== Notification Preferences Routes ====================

@notifications_router.get("/preferences")
async def get_notification_preferences(
    user_id: int = Depends(verify_token)
):
    """
    Get user's notification preferences.
    
    Returns the user's notification settings for different event types.
    """
    try:
        db = DbManager()
        
        query = """
            SELECT notification_preferences
            FROM users
            WHERE id = %s
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (user_id,))
                result = cursor.fetchone()
        
        if not result:
            # Return default preferences
            return {
                "success": True,
                "preferences": {
                    "content_published": True,
                    "workflow_completed": True,
                    "agent_updates": True,
                    "platform_issues": True,
                    "billing_alerts": True,
                    "email_notifications": True,
                    "push_notifications": True
                }
            }
        
        return {
            "success": True,
            "preferences": result.get("notification_preferences", {})
        }
    
    except Exception as e:
        logger.error(f"Get notification preferences error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get notification preferences"
        )


@notifications_router.put("/preferences")
async def update_notification_preferences(
    data: UpdatePreferencesRequest,
    user_id: int = Depends(verify_token)
):
    """
    Update user's notification preferences.
    
    Updates which types of notifications the user wants to receive.
    """
    try:
        db = DbManager()
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                # Update user's notification preferences
                update_query = """
                    UPDATE users
                    SET notification_preferences = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    RETURNING notification_preferences
                    """
                cursor.execute(update_query, (json.dumps(data.preferences), user_id))
                
                result = cursor.fetchone()
                conn.commit()
        
        logger.info(f"Updated notification preferences for user {user_id}")
        
        return {
            "success": True,
            "message": "Notification preferences updated",
            "preferences": result.get("notification_preferences")
        }
    
    except Exception as e:
        logger.error(f"Update notification preferences error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to update notification preferences"
        )
