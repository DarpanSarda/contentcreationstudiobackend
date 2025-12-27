"""
Helper functions to send notifications from anywhere in the app
"""

from utils.DbManager import DbManager
import logging

logger = logging.getLogger(__name__)


async def send_user_notification(
    user_id: int,
    title: str,
    body: str,
    notification_type: str,
    url: str = "/dashboard",
    check_preferences: bool = True,
    data: dict = None
):
    """
    Send notification to a specific user via WebSocket and save to database.
    
    Args:
        user_id: User ID to send notification to
        title: Notification title
        body: Notification body
        notification_type: Type of notification (content_published, workflow_completed, etc.)
        url: URL to open when clicked
        check_preferences: Whether to check user's notification preferences
        data: Additional metadata to store
        
    Returns:
        int: Notification ID if saved successfully, None otherwise
    """
    try:
        db = DbManager()
        notification_id = None
        
        # Save to database first (always save to history)
        save_query = """
            INSERT INTO user_notifications (user_id, title, body, type, url, data)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id
        """
        
        import json
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(
                    save_query,
                    (user_id, title, body, notification_type, url, json.dumps(data) if data else None)
                )
                result = cursor.fetchone()
                notification_id = result['id']
                conn.commit()
        
        logger.info(f"Saved notification {notification_id} to database for user {user_id}")
        
        # Check if user has notifications enabled
        should_send = True
        if check_preferences:
            pref_query = """
                SELECT notification_preferences
                FROM users
                WHERE id = %s
            """
            
            with db.get_connection() as conn:
                with db.get_cursor(connection=conn) as cursor:
                    cursor.execute(pref_query, (user_id,))
                    result = cursor.fetchone()
            
            if result:
                prefs = result.get("notification_preferences", {})
                
                # Check if notifications are enabled globally
                if not prefs.get("push_notifications", True):
                    logger.info(f"Notifications disabled for user {user_id}")
                    should_send = False
                
                # Check if this specific notification type is enabled
                elif not prefs.get(notification_type, True):
                    logger.info(f"Notification type {notification_type} disabled for user {user_id}")
                    should_send = False
        
        # Send via WebSocket if enabled
        if should_send:
            # Import here to avoid circular dependency
            from routers.websocket import manager
            
            notification_data = {
                "id": notification_id,
                "title": title,
                "body": body,
                "type": notification_type,
                "url": url,
                "data": data,
                "created_at": "now"
            }
            
            sent = await manager.send_notification(user_id, notification_data)
            
            if sent:
                logger.info(f"Sent {notification_type} notification to user {user_id} via WebSocket")
            else:
                logger.info(f"User {user_id} not connected - notification saved to history")
        
        return notification_id
    
    except Exception as e:
        logger.error(f"Failed to send notification to user {user_id}: {e}")
        return None


async def send_workflow_notification(user_id: int, workflow_id: str, topic: str, status: str):
    """
    Send workflow-related notification.
    
    Args:
        user_id: User ID
        workflow_id: Workflow ID
        topic: Workflow topic/title
        status: Workflow status (completed, failed, etc.)
    """
    if status == "completed":
        return await send_user_notification(
            user_id=user_id,
            title="Workflow Completed ✓",
            body=f"Content generation for '{topic}' is complete",
            notification_type="workflow_completed",
            url=f"/workflow/{workflow_id}"
        )
    elif status == "failed":
        return await send_user_notification(
            user_id=user_id,
            title="Workflow Failed",
            body=f"Content generation for '{topic}' encountered an error",
            notification_type="agent_updates",
            url=f"/workflow/{workflow_id}"
        )


async def send_content_notification(user_id: int, content_id: int, content_title: str, action: str):
    """
    Send content-related notification.
    
    Args:
        user_id: User ID
        content_id: Content ID
        content_title: Content title
        action: Action performed (published, approved, etc.)
    """
    if action == "published":
        return await send_user_notification(
            user_id=user_id,
            title="Content Published Successfully",
            body=f"Your content '{content_title}' has been published",
            notification_type="content_published",
            url=f"/content/{content_id}"
        )
    elif action == "approved":
        return await send_user_notification(
            user_id=user_id,
            title="Content Approved",
            body=f"Your content '{content_title}' has been approved",
            notification_type="content_published",
            url=f"/content/{content_id}"
        )


async def send_platform_notification(user_id: int, platform: str, issue: str):
    """
    Send platform connection issue notification.
    
    Args:
        user_id: User ID
        platform: Platform name (WordPress, Medium, etc.)
        issue: Issue description
    """
    return await send_user_notification(
        user_id=user_id,
        title=f"{platform} Connection Issue",
        body=issue,
        notification_type="platform_issues",
        url="/settings?tab=platforms"
    )


async def send_billing_notification(user_id: int, message: str, alert_type: str = "warning"):
    """
    Send billing-related notification.
    
    Args:
        user_id: User ID
        message: Notification message
        alert_type: Type of alert (warning, critical, info)
    """
    titles = {
        "warning": "Quota Warning",
        "critical": "Quota Exceeded",
        "info": "Billing Update"
    }
    
    return await send_user_notification(
        user_id=user_id,
        title=titles.get(alert_type, "Billing Alert"),
        body=message,
        notification_type="billing_alerts",
        url="/settings?tab=billing"
    )
