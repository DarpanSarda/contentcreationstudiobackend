from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional
from pydantic import BaseModel
from services.ContentService import ContentService
from utils.AuthUtils import AuthUtils
from utils.RedisManager import RedisManager
import logging

content_router = APIRouter()
content_service = ContentService()
redis_manager = RedisManager()
security = HTTPBearer()
logger = logging.getLogger(__name__)


class ContentCreate(BaseModel):
    title: str
    body: Optional[str] = ""
    status: Optional[str] = "draft"
    content_type: Optional[str] = "article"


class ContentUpdate(BaseModel):
    title: Optional[str] = None
    body: Optional[str] = None
    status: Optional[str] = None
    content_type: Optional[str] = None


def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Verify JWT token and return user_id"""
    token = credentials.credentials

    # Check blacklist
    if redis_manager.exists(f"blacklist:{token}"):
        raise HTTPException(status_code=401, detail="Token invalid")

    # Verify token
    payload = AuthUtils.verify_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid token")

    return payload.get("user_id")


@content_router.post("/")
async def create_content(data: ContentCreate, user_id: int = Depends(verify_token)):
    """Create new content"""
    try:
        content_data = data.model_dump()
        result = content_service.create_content(user_id, content_data)

        if not result.get("success"):
            raise HTTPException(
                status_code=400,
                detail=result.get("message", "Failed to create content")
            )

        return {
            "message": "Content created successfully",
            "content": result["content"]
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Create content error: {e}")
        raise HTTPException(status_code=500, detail="Failed to create content")


@content_router.get("/{content_id}")
async def get_content_by_id(content_id: int, user_id: int = Depends(verify_token)):
    """Get content by ID"""
    try:
        content = content_service.get_content_by_id(content_id)

        if not content:
            raise HTTPException(status_code=404, detail="Content not found")

        # Verify ownership for private content
        if content.get("status") == "private" and content.get("user_id") != user_id:
            raise HTTPException(status_code=403, detail="Access denied")

        return {"content": content}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get content error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get content")


@content_router.get("/")
async def get_all_content(
    user_id: int = Depends(verify_token),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: Optional[str] = None,
    content_type: Optional[str] = None,
    my_content: bool = False
):
    """
    Get all content with pagination and filters

    Args:
        limit: Number of items (1-100)
        offset: Number of items to skip
        status: Filter by status
        content_type: Filter by content type
        my_content: If True, only return current user's content
    """
    try:
        filters = {}
        if status:
            filters["status"] = status
        if content_type:
            filters["content_type"] = content_type
        if my_content:
            filters["user_id"] = user_id

        content_list = content_service.get_all_content(limit, offset, filters)
        total_count = content_service.get_content_count(
            user_id=user_id if my_content else None,
            filters=filters if not my_content else {"status": status, "content_type": content_type}
        )

        return {
            "content": content_list,
            "pagination": {
                "total": total_count,
                "limit": limit,
                "offset": offset,
                "has_more": (offset + limit) < total_count
            }
        }

    except Exception as e:
        logger.error(f"Get all content error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get content")


@content_router.get("/user/my-content")


@content_router.get("/my")
async def get_my_content_v2(
    user_id: int = Depends(verify_token),
    page: int = Query(1, ge=1),
    per_page: int = Query(10, ge=1, le=100),
    status: Optional[str] = Query(None)
):
    """
    Get current user's content with frontend-compatible format.
    
    Query Parameters:
        page: Page number (default: 1)
        per_page: Items per page (default: 10)
        status: Filter by status (all, draft, published, scheduled)
    """
    try:
        offset = (page - 1) * per_page
        
        # Build filters
        filters = {}
        if status and status != "all":
            filters["status"] = status
        
        # Get content
        content_list = content_service.get_content_by_user(user_id, per_page, offset)
        
        # Get total count with filters
        total_count = content_service.get_content_count(
            user_id=user_id,
            filters=filters if filters else None
        )
        
        return {
            "content": content_list,
            "total": total_count,
            "page": page,
            "per_page": per_page
        }
    
    except Exception as e:
        logger.error(f"Get my content error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get content")

async def get_my_content(
    user_id: int = Depends(verify_token),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    """Get current user's content"""
    try:
        content_list = content_service.get_content_by_user(user_id, limit, offset)
        total_count = content_service.get_content_count(user_id=user_id)

        return {
            "content": content_list,
            "pagination": {
                "total": total_count,
                "limit": limit,
                "offset": offset,
                "has_more": (offset + limit) < total_count
            }
        }

    except Exception as e:
        logger.error(f"Get my content error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get content")


@content_router.put("/{content_id}")
async def update_content(
    content_id: int,
    data: ContentUpdate,
    user_id: int = Depends(verify_token)
):
    """Update content"""
    try:
        # Convert to dict and remove None values
        update_data = {k: v for k, v in data.model_dump().items() if v is not None}

        if not update_data:
            raise HTTPException(status_code=400, detail="No data provided")

        result = content_service.update_content(content_id, user_id, update_data)

        if not result.get("success"):
            error = result.get("error")
            if error == "NOT_FOUND":
                raise HTTPException(status_code=404, detail="Content not found")
            elif error == "FORBIDDEN":
                raise HTTPException(status_code=403, detail=result.get("message"))
            else:
                raise HTTPException(status_code=400, detail=result.get("message"))

        return {
            "message": "Content updated successfully",
            "content": result["content"]
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Update content error: {e}")
        raise HTTPException(status_code=500, detail="Failed to update content")


@content_router.delete("/{content_id}")
async def delete_content(content_id: int, user_id: int = Depends(verify_token)):
    """Delete content"""
    try:
        result = content_service.delete_content(content_id, user_id)

        if not result.get("success"):
            error = result.get("error")
            if error == "NOT_FOUND":
                raise HTTPException(status_code=404, detail="Content not found")
            elif error == "FORBIDDEN":
                raise HTTPException(status_code=403, detail=result.get("message"))
            else:
                raise HTTPException(status_code=400, detail=result.get("message"))

        return {"message": "Content deleted successfully"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Delete content error: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete content")


@content_router.get("/search/")
async def search_content(
    q: str = Query(..., min_length=1),
    user_id: int = Depends(verify_token),
    my_content: bool = False,
    limit: int = Query(50, ge=1, le=100)
):
    """
    Search content by title or body

    Args:
        q: Search query
        my_content: If True, only search in current user's content
        limit: Number of results
    """
    try:
        results = content_service.search_content(
            query=q,
            user_id=user_id if my_content else None,
            limit=limit
        )

        return {
            "results": results,
            "count": len(results),
            "query": q
        }

    except Exception as e:
        logger.error(f"Search content error: {e}")
        raise HTTPException(status_code=500, detail="Failed to search content")


@content_router.get("/stats/overview")
async def get_content_stats(user_id: int = Depends(verify_token)):
    """Get content statistics for current user"""
    try:
        total_count = content_service.get_content_count(user_id=user_id)
        draft_count = content_service.get_content_count(
            user_id=user_id,
            filters={"status": "draft"}
        )
        published_count = content_service.get_content_count(
            user_id=user_id,
            filters={"status": "published"}
        )

        return {
            "stats": {
                "total": total_count,
                "draft": draft_count,
                "published": published_count,
                "other": total_count - draft_count - published_count
            }
        }

    except Exception as e:
        logger.error(f"Get stats error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get statistics")


@content_router.post("/{content_id}/duplicate")
async def duplicate_content(content_id: int, user_id: int = Depends(verify_token)):
    """Duplicate content"""
    try:
        # Get original content
        original = content_service.get_content_by_id(content_id)

        if not original:
            raise HTTPException(status_code=404, detail="Content not found")

        # Verify ownership
        if original.get("user_id") != user_id:
            raise HTTPException(status_code=403, detail="Access denied")

        # Create duplicate
        duplicate_data = {
            "title": f"{original.get('title')} (Copy)",
            "body": original.get("body"),
            "status": "draft",
            "content_type": original.get("content_type")
        }

        result = content_service.create_content(user_id, duplicate_data)

        if not result.get("success"):
            raise HTTPException(status_code=400, detail="Failed to duplicate content")

        return {
            "message": "Content duplicated successfully",
            "content": result["content"]
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Duplicate content error: {e}")
        raise HTTPException(status_code=500, detail="Failed to duplicate content")


@content_router.post("/{content_id}/approve")
async def approve_content(content_id: int, user_id: int = Depends(verify_token)):
    """Approve content (change status to published)"""
    try:
        result = content_service.update_content(
            content_id,
            user_id,
            {"status": "published"}
        )

        if not result.get("success"):
            error = result.get("error")
            if error == "NOT_FOUND":
                raise HTTPException(status_code=404, detail="Content not found")
            elif error == "FORBIDDEN":
                raise HTTPException(status_code=403, detail=result.get("message"))
            else:
                raise HTTPException(status_code=400, detail=result.get("message"))

        return {
            "message": "Content approved and published successfully",
            "content": result["content"]
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Approve content error: {e}")
        raise HTTPException(status_code=500, detail="Failed to approve content")
