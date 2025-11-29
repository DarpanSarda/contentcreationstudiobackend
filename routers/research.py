"""
Research router - Research content management
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import logging
import json
from utils.AuthUtils import AuthUtils
from utils.RedisManager import RedisManager
from services.ContentService import ContentService

research_router = APIRouter()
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


@research_router.get("/")
async def get_all_research(
    limit: int = 20,
    offset: int = 0,
    user_id: int = Depends(verify_token)
):
    """
    Get all research items for user

    Returns all research content items with pagination
    """
    try:
        content_service = ContentService()

        research_items = content_service.get_content_by_user(
            user_id=user_id,
            limit=limit,
            offset=offset
        )

        research = [
            item for item in research_items
            if item.get('content_type') == 'research'
        ]

        research_list = []
        for item in research:
            body_data = item.get('body', '{}')
            if isinstance(body_data, str):
                try:
                    research_data = json.loads(body_data)
                except json.JSONDecodeError:
                    research_data = {}
            else:
                research_data = body_data

            research_list.append({
                "id": item.get("id"),
                "topic": item.get("title"),
                "summary": research_data.get("summary", ""),
                "depth": research_data.get("depth", "basic"),
                "sources_count": len(research_data.get("sources", [])),
                "created_at": str(item.get("created_at", "")),
                "updated_at": str(item.get("updated_at", ""))
            })

        return {
            "success": True,
            "research": research_list,
            "total": len(research_list),
            "limit": limit,
            "offset": offset
        }

    except Exception as e:
        logger.error(f"Get all research error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get research items"
        )


@research_router.get("/{research_id}")
async def get_research_by_id(
    research_id: int,
    user_id: int = Depends(verify_token)
):
    """
    Get single research item

    Returns full research data including summary, sources, key findings, etc.
    """
    try:
        content_service = ContentService()

        research = content_service.get_content_by_id(research_id)

        if not research:
            raise HTTPException(
                status_code=404,
                detail="Research not found"
            )

        if research.get('user_id') != user_id:
            raise HTTPException(
                status_code=403,
                detail="Not authorized to access this research"
            )

        if research.get('content_type') != 'research':
            raise HTTPException(
                status_code=400,
                detail="Content is not a research item"
            )

        body_data = research.get('body', '{}')
        if isinstance(body_data, str):
            try:
                research_data = json.loads(body_data)
            except json.JSONDecodeError:
                research_data = {}
        else:
            research_data = body_data

        return {
            "success": True,
            "research_id": research_id,
            "topic": research.get("title"),
            "research_data": {
                "topic": research_data.get("topic"),
                "depth": research_data.get("depth"),
                "summary": research_data.get("summary"),
                "key_findings": research_data.get("key_findings", []),
                "sources": research_data.get("sources", []),
                "recommendations": research_data.get("recommendations", []),
                "queries_used": research_data.get("queries_used", [])
            },
            "metadata": {
                "created_at": str(research.get("created_at", "")),
                "updated_at": str(research.get("updated_at", "")),
                "status": research.get("status")
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get research by ID error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get research item"
        )


@research_router.delete("/{research_id}")
async def delete_research(
    research_id: int,
    user_id: int = Depends(verify_token)
):
    """
    Delete research item

    Permanently deletes a research item and its associated data
    """
    try:
        content_service = ContentService()

        research = content_service.get_content_by_id(research_id)

        if not research:
            raise HTTPException(
                status_code=404,
                detail="Research not found"
            )

        if research.get('user_id') != user_id:
            raise HTTPException(
                status_code=403,
                detail="Not authorized to delete this research"
            )

        if research.get('content_type') != 'research':
            raise HTTPException(
                status_code=400,
                detail="Content is not a research item"
            )

        result = content_service.delete_content(research_id, user_id)

        if not result.get("success"):
            raise HTTPException(
                status_code=500,
                detail=result.get("message", "Failed to delete research")
            )

        logger.info(f"Research {research_id} deleted by user {user_id}")

        return {
            "success": True,
            "message": "Research deleted successfully",
            "research_id": research_id
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Delete research error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to delete research item"
        )


@research_router.get("/{research_id}/sources")
async def get_research_sources(
    research_id: int,
    user_id: int = Depends(verify_token)
):
    """
    Get sources for a specific research item

    Returns all sources used in the research
    """
    try:
        content_service = ContentService()

        research = content_service.get_content_by_id(research_id)

        if not research:
            raise HTTPException(
                status_code=404,
                detail="Research not found"
            )

        if research.get('user_id') != user_id:
            raise HTTPException(
                status_code=403,
                detail="Not authorized to access this research"
            )

        body_data = research.get('body', '{}')
        if isinstance(body_data, str):
            try:
                research_data = json.loads(body_data)
            except json.JSONDecodeError:
                research_data = {}
        else:
            research_data = body_data

        sources = research_data.get("sources", [])

        return {
            "success": True,
            "research_id": research_id,
            "sources": sources,
            "total_sources": len(sources)
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get research sources error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get research sources"
        )


@research_router.get("/{research_id}/related")
async def get_related_research(
    research_id: int,
    limit: int = 5,
    user_id: int = Depends(verify_token)
):
    """
    Get related research items

    Returns research items with similar topics (based on simple keyword matching)
    """
    try:
        content_service = ContentService()

        research = content_service.get_content_by_id(research_id)

        if not research:
            raise HTTPException(
                status_code=404,
                detail="Research not found"
            )

        if research.get('user_id') != user_id:
            raise HTTPException(
                status_code=403,
                detail="Not authorized to access this research"
            )

        topic = research.get("title", "")
        keywords = topic.lower().split()[:3]

        if not keywords:
            return {
                "success": True,
                "research_id": research_id,
                "related": [],
                "total": 0
            }

        all_research = content_service.get_content_by_user(user_id=user_id, limit=100)

        related = []
        for item in all_research:
            if item.get('content_type') == 'research' and item.get('id') != research_id:
                item_title = item.get('title', '').lower()
                if any(keyword in item_title for keyword in keywords):
                    body_data = item.get('body', '{}')
                    if isinstance(body_data, str):
                        try:
                            research_data = json.loads(body_data)
                        except json.JSONDecodeError:
                            research_data = {}
                    else:
                        research_data = body_data

                    related.append({
                        "id": item.get("id"),
                        "topic": item.get("title"),
                        "summary": research_data.get("summary", ""),
                        "created_at": str(item.get("created_at", ""))
                    })

                    if len(related) >= limit:
                        break

        return {
            "success": True,
            "research_id": research_id,
            "related": related,
            "total": len(related)
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get related research error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get related research"
        )
