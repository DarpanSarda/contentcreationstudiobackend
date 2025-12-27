"""
Content tracking middleware and helper functions
"""

from fastapi import Request
from typing import Optional
import logging
from utils.DbManager import DbManager

logger = logging.getLogger(__name__)


def track_content_view(
    content_id: int,
    user_id: Optional[int] = None,
    request: Optional[Request] = None
) -> bool:
    """
    Track a content view.
    
    Args:
        content_id: ID of the content being viewed
        user_id: Optional user ID (if authenticated)
        request: Optional FastAPI request object for IP/user-agent
        
    Returns:
        bool: Success status
    """
    try:
        db = DbManager()
        
        viewer_ip = None
        user_agent = None
        referrer = None
        
        if request:
            viewer_ip = request.client.host if request.client else None
            user_agent = request.headers.get("user-agent")
            referrer = request.headers.get("referer")
        
        query = """
            INSERT INTO content_views (content_id, user_id, viewer_ip, user_agent, referrer)
            VALUES (%s, %s, %s, %s, %s)
        """
        
        db.execute_update(query, (content_id, user_id, viewer_ip, user_agent, referrer))
        logger.debug(f"Tracked view for content {content_id}")
        return True
        
    except Exception as e:
        logger.error(f"Error tracking content view: {e}")
        return False


def track_content_engagement(
    content_id: int,
    engagement_type: str,
    user_id: Optional[int] = None,
    metadata: Optional[dict] = None
) -> bool:
    """
    Track content engagement (click, share, like, etc).
    
    Args:
        content_id: ID of the content
        engagement_type: Type of engagement ('click', 'share', 'like', 'comment', 'download')
        user_id: Optional user ID
        metadata: Optional metadata dict
        
    Returns:
        bool: Success status
    """
    try:
        import json
        db = DbManager()
        
        metadata_json = json.dumps(metadata) if metadata else '{}'
        
        query = """
            INSERT INTO content_engagement (content_id, user_id, engagement_type, metadata)
            VALUES (%s, %s, %s, %s)
        """
        
        db.execute_update(query, (content_id, user_id, engagement_type, metadata_json))
        logger.debug(f"Tracked {engagement_type} for content {content_id}")
        return True
        
    except Exception as e:
        logger.error(f"Error tracking engagement: {e}")
        return False
