"""
Agent Router - Endpoints for AI-powered agents
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from typing import Optional
import logging
from agents.ResearchAgent import ResearchAgent
from agents.WritingAgent import WritingAgent
from agents.ImageAgent import ImageGenerationAgent
from services.ContentService import ContentService
from utils.AuthUtils import AuthUtils
from utils.RedisManager import RedisManager
from utils.DbManager import DbManager

agent_router = APIRouter()
security = HTTPBearer()
logger = logging.getLogger(__name__)

# Initialize services
research_agent = ResearchAgent()
writing_agent = WritingAgent()
image_agent = ImageGenerationAgent()
content_service = ContentService()
redis_manager = RedisManager()


class ResearchRequest(BaseModel):
    topic: str
    depth: Optional[str] = "advanced"  # basic, advanced, comprehensive


class WriteRequest(BaseModel):
    research_id: Optional[int] = None
    topic: str
    content_type: Optional[str] = "article"
    tone: Optional[str] = "professional"
    length: Optional[str] = "medium"
    include_seo: Optional[bool] = True
    use_brand_voice: Optional[bool] = False


class ImageGenerationRequest(BaseModel):
    prompt: str
    style: Optional[str] = "realistic"
    aspect_ratio: Optional[str] = "1:1"
    negative_prompt: Optional[str] = ""
    enhance_prompt: Optional[bool] = True
    num_images: Optional[int] = 1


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


@agent_router.post("/research")
async def research(data: ResearchRequest, user_id: int = Depends(verify_token)):
    """
    Start a research task using ResearchAgent.

    Args:
        topic: Research topic or question
        depth: Research depth (basic, advanced, comprehensive)

    Returns:
        Research results with analysis, sources, and key findings
    """
    try:
        # Validate depth
        valid_depths = ["basic", "advanced", "comprehensive"]
        if data.depth not in valid_depths:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid depth. Must be one of: {', '.join(valid_depths)}"
            )

        logger.info(f"Starting research for user {user_id}: {data.topic[:50]}...")

        # Execute research
        result = await research_agent.research(
            topic=data.topic,
            user_id=user_id,
            depth=data.depth
        )

        if not result.get("success"):
            error = result.get("error", "UNKNOWN_ERROR")
            message = result.get("message", "Research failed")

            # Map errors to HTTP status codes
            status_code = {
                "EMPTY_TOPIC": 400,
                "QUERY_GENERATION_FAILED": 500,
                "SEARCH_FAILED": 503,
                "ANALYSIS_FAILED": 500,
                "RESEARCH_ERROR": 500
            }.get(error, 500)

            raise HTTPException(status_code=status_code, detail=message)

        logger.info(f"Research completed successfully: {result.get('research_id')}")

        return {
            "message": "Research completed successfully",
            "research_id": result.get("research_id"),
            "topic": data.topic,
            "depth": data.depth,
            "summary": result.get("research_data", {}).get("summary"),
            "key_findings": result.get("research_data", {}).get("key_findings", []),
            "recommendations": result.get("research_data", {}).get("recommendations", []),
            "related_topics": result.get("research_data", {}).get("related_topics", []),
            "sources_count": result.get("metadata", {}).get("sources_found", 0),
            "metadata": result.get("metadata")
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Research error: {e}")
        raise HTTPException(status_code=500, detail="Failed to complete research")


@agent_router.get("/research/{research_id}")
async def get_research_by_id(research_id: int, user_id: int = Depends(verify_token)):
    """
    Get research results by ID.

    Args:
        research_id: Content ID of the research

    Returns:
        Full research data including all sources and analysis
    """
    try:
        # Get research from content service
        content = content_service.get_content_by_id(research_id)

        if not content:
            raise HTTPException(status_code=404, detail="Research not found")

        # Verify ownership
        if content.get("user_id") != user_id:
            raise HTTPException(status_code=403, detail="Access denied")

        # Verify it's research content
        if content.get("content_type") != "research":
            raise HTTPException(status_code=400, detail="Content is not research")

        # Parse research data from body
        import json
        try:
            research_data = json.loads(content.get("body", "{}"))
        except json.JSONDecodeError:
            research_data = {}

        logger.info(f"Retrieved research {research_id} for user {user_id}")

        return {
            "research_id": research_id,
            "title": content.get("title"),
            "status": content.get("status"),
            "created_at": content.get("created_at"),
            "updated_at": content.get("updated_at"),
            "research_data": research_data
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get research error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get research")


@agent_router.get("/research")
async def list_research(
    user_id: int = Depends(verify_token),
    limit: int = 20,
    offset: int = 0
):
    """
    List all research for the current user.

    Args:
        limit: Number of results to return
        offset: Number of results to skip

    Returns:
        List of research items with metadata
    """
    try:
        # Get all research content for user
        filters = {
            "user_id": user_id,
            "content_type": "research"
        }

        research_list = content_service.get_all_content(limit, offset, filters)
        total_count = content_service.get_content_count(user_id=user_id, filters={"content_type": "research"})

        # Parse research data for each item (just summaries)
        import json
        results = []
        for item in research_list:
            try:
                research_data = json.loads(item.get("body", "{}"))
                results.append({
                    "research_id": item.get("id"),
                    "title": item.get("title"),
                    "topic": research_data.get("topic", ""),
                    "summary": research_data.get("summary", "")[:200] + "..." if len(research_data.get("summary", "")) > 200 else research_data.get("summary", ""),
                    "depth": research_data.get("depth", "advanced"),
                    "total_sources": research_data.get("total_sources", 0),
                    "created_at": item.get("created_at"),
                    "status": item.get("status")
                })
            except json.JSONDecodeError:
                logger.warning(f"Failed to parse research data for ID {item.get('id')}")
                continue

        logger.info(f"Listed {len(results)} research items for user {user_id}")

        return {
            "research": results,
            "pagination": {
                "total": total_count,
                "limit": limit,
                "offset": offset,
                "has_more": (offset + limit) < total_count
            }
        }

    except Exception as e:
        logger.error(f"List research error: {e}")
        raise HTTPException(status_code=500, detail="Failed to list research")


@agent_router.delete("/research/{research_id}")
async def delete_research(research_id: int, user_id: int = Depends(verify_token)):
    """
    Delete research by ID.

    Args:
        research_id: Content ID of the research

    Returns:
        Success message
    """
    try:
        result = content_service.delete_content(research_id, user_id)

        if not result.get("success"):
            error = result.get("error")
            if error == "NOT_FOUND":
                raise HTTPException(status_code=404, detail="Research not found")
            elif error == "FORBIDDEN":
                raise HTTPException(status_code=403, detail=result.get("message"))
            else:
                raise HTTPException(status_code=400, detail=result.get("message"))

        logger.info(f"Deleted research {research_id} for user {user_id}")

        return {"message": "Research deleted successfully"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Delete research error: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete research")


# Placeholder endpoints for future implementation

@agent_router.post("/write")
async def write(data: WriteRequest, user_id: int = Depends(verify_token)):
    """
    Generate content using AI writing agent.

    Args:
        research_id: Optional research ID to base content on
        topic: Content topic/title
        content_type: Type of content (article, blog, social, etc.)
        tone: Writing tone (professional, casual, friendly, etc.)
        length: Content length (short, medium, long)
        include_seo: Generate SEO metadata
        use_brand_voice: Use user's brand voice

    Returns:
        Generated content with metadata
    """
    try:
        logger.info(f"Starting content writing for user {user_id}: {data.topic[:50]}...")

        # Prepare options
        options = {
            "topic": data.topic,
            "content_type": data.content_type,
            "tone": data.tone,
            "length": data.length,
            "include_seo": data.include_seo,
            "use_brand_voice": data.use_brand_voice
        }

        # Execute writing
        result = await writing_agent.write(
            research_id=data.research_id,
            user_id=user_id,
            options=options
        )

        if not result.get("success"):
            error = result.get("error", "UNKNOWN_ERROR")
            message = result.get("message", "Writing failed")

            # Map errors to HTTP status codes
            status_code = {
                "NOT_FOUND": 404,
                "FORBIDDEN": 403,
                "OUTLINE_GENERATION_FAILED": 500,
                "CONTENT_GENERATION_FAILED": 500,
                "SAVE_FAILED": 500,
                "WRITING_ERROR": 500
            }.get(error, 500)

            raise HTTPException(status_code=status_code, detail=message)

        logger.info(f"Content writing completed successfully: {result.get('content_id')}")

        content_data = result.get("content_data", {})

        return {
            "message": "Content generated successfully",
            "content_id": result.get("content_id"),
            "title": content_data.get("title"),
            "content": content_data.get("content"),
            "word_count": content_data.get("word_count"),
            "seo": content_data.get("seo"),
            "metadata": result.get("metadata")
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Write error: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate content")


@agent_router.get("/write/{content_id}")
async def get_write_by_id(content_id: int, user_id: int = Depends(verify_token)):
    """
    Get generated content by ID.

    Args:
        content_id: Content ID

    Returns:
        Full content data
    """
    try:
        # Get content from content service
        content = content_service.get_content_by_id(content_id)

        if not content:
            raise HTTPException(status_code=404, detail="Content not found")

        # Verify ownership
        if content.get("user_id") != user_id:
            raise HTTPException(status_code=403, detail="Access denied")

        # Verify it's written content
        if content.get("content_type") not in ["article", "blog", "social"]:
            raise HTTPException(status_code=400, detail="Content is not written content")

        # Parse content data from body
        import json
        try:
            content_data = json.loads(content.get("body", "{}"))
        except json.JSONDecodeError:
            content_data = {}

        logger.info(f"Retrieved content {content_id} for user {user_id}")

        return {
            "content_id": content_id,
            "title": content.get("title"),
            "status": content.get("status"),
            "created_at": content.get("created_at"),
            "updated_at": content.get("updated_at"),
            "content_data": content_data
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get content error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get content")


@agent_router.post("/generate-image")
async def generate_image(data: ImageGenerationRequest, user_id: int = Depends(verify_token)):
    """
    Generate image using AI.

    Args:
        prompt: Image description/prompt
        style: Visual style (realistic, artistic, cartoon, etc.)
        aspect_ratio: Image aspect ratio (1:1, 16:9, 9:16, etc.)
        negative_prompt: What to avoid in the image
        enhance_prompt: Whether to enhance prompt with LLM
        num_images: Number of images to generate (1-4)

    Returns:
        Generated image data with URLs
    """
    try:
        logger.info(f"Starting image generation for user {user_id}: {data.prompt[:50]}...")

        # Prepare options
        options = {
            "prompt": data.prompt,
            "style": data.style,
            "aspect_ratio": data.aspect_ratio,
            "negative_prompt": data.negative_prompt,
            "enhance_prompt": data.enhance_prompt,
            "num_images": data.num_images
        }

        # Execute image generation
        result = await image_agent.generate(
            user_id=user_id,
            options=options
        )

        if not result.get("success"):
            error = result.get("error", "UNKNOWN_ERROR")
            message = result.get("message", "Image generation failed")

            # Map errors to HTTP status codes
            status_code = {
                "EMPTY_PROMPT": 400,
                "PROMPT_TOO_SHORT": 400,
                "INVALID_STYLE": 400,
                "INVALID_ASPECT_RATIO": 400,
                "INVALID_NUM_IMAGES": 400,
                "GENERATION_FAILED": 500,
                "SAVE_FAILED": 500,
                "GENERATION_ERROR": 500
            }.get(error, 500)

            raise HTTPException(status_code=status_code, detail=message)

        logger.info(f"Image generation completed successfully: {result.get('image_id')}")

        image_data = result.get("image_data", {})

        return {
            "message": "Images generated successfully",
            "image_id": result.get("image_id"),
            "original_prompt": image_data.get("original_prompt"),
            "enhanced_prompt": image_data.get("enhanced_prompt"),
            "style": image_data.get("style"),
            "images": image_data.get("images", []),
            "metadata": result.get("metadata")
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Image generation error: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate images")


@agent_router.get("/generate-image/{image_id}")
async def get_image_by_id(image_id: int, user_id: int = Depends(verify_token)):
    """
    Get generated image by ID.

    Args:
        image_id: Image content ID

    Returns:
        Full image data including URLs and metadata
    """
    try:
        # Get image from content service
        content = content_service.get_content_by_id(image_id)

        if not content:
            raise HTTPException(status_code=404, detail="Image not found")

        # Verify ownership
        if content.get("user_id") != user_id:
            raise HTTPException(status_code=403, detail="Access denied")

        # Verify it's image content
        if content.get("content_type") != "image":
            raise HTTPException(status_code=400, detail="Content is not an image")

        # Parse image data from body
        import json
        try:
            image_data = json.loads(content.get("body", "{}"))
        except json.JSONDecodeError:
            image_data = {}

        logger.info(f"Retrieved image {image_id} for user {user_id}")

        return {
            "image_id": image_id,
            "title": content.get("title"),
            "status": content.get("status"),
            "created_at": content.get("created_at"),
            "updated_at": content.get("updated_at"),
            "image_data": image_data
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get image error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get image")


@agent_router.get("/generate-image")
async def list_images(
    user_id: int = Depends(verify_token),
    limit: int = 20,
    offset: int = 0
):
    """
    List all generated images for the current user.

    Args:
        limit: Number of results to return
        offset: Number of results to skip

    Returns:
        List of images with metadata
    """
    try:
        # Get all image content for user
        filters = {
            "user_id": user_id,
            "content_type": "image"
        }

        image_list = content_service.get_all_content(limit, offset, filters)
        total_count = content_service.get_content_count(user_id=user_id, filters={"content_type": "image"})

        # Parse image data for each item
        import json
        results = []
        for item in image_list:
            try:
                image_data = json.loads(item.get("body", "{}"))
                results.append({
                    "image_id": item.get("id"),
                    "title": item.get("title"),
                    "original_prompt": image_data.get("original_prompt", ""),
                    "style": image_data.get("style", ""),
                    "aspect_ratio": image_data.get("aspect_ratio", ""),
                    "num_images": image_data.get("num_images", 0),
                    "created_at": item.get("created_at"),
                    "status": item.get("status")
                })
            except json.JSONDecodeError:
                logger.warning(f"Failed to parse image data for ID {item.get('id')}")
                continue

        logger.info(f"Listed {len(results)} images for user {user_id}")

        return {
            "images": results,
            "pagination": {
                "total": total_count,
                "limit": limit,
                "offset": offset,
                "has_more": (offset + limit) < total_count
            }
        }

    except Exception as e:
        logger.error(f"List images error: {e}")
        raise HTTPException(status_code=500, detail="Failed to list images")


@agent_router.delete("/generate-image/{image_id}")
async def delete_image(image_id: int, user_id: int = Depends(verify_token)):
    """
    Delete generated image by ID.

    Args:
        image_id: Image content ID

    Returns:
        Success message
    """
    try:
        result = content_service.delete_content(image_id, user_id)

        if not result.get("success"):
            error = result.get("error")
            if error == "NOT_FOUND":
                raise HTTPException(status_code=404, detail="Image not found")
            elif error == "FORBIDDEN":
                raise HTTPException(status_code=403, detail=result.get("message"))
            else:
                raise HTTPException(status_code=400, detail=result.get("message"))

        logger.info(f"Deleted image {image_id} for user {user_id}")

        return {"message": "Image deleted successfully"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Delete image error: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete image")


@agent_router.get("/styles")
async def get_supported_styles(_: int = Depends(verify_token)):
    """
    Get list of supported image styles and aspect ratios.

    Returns:
        List of available styles and aspect ratios
    """
    return {
        "styles": image_agent.get_supported_styles(),
        "aspect_ratios": image_agent.get_supported_ratios()
    }


@agent_router.post("/generate-video")
async def generate_video(user_id: int = Depends(verify_token)):
    """
    Generate video using AI.

    Note: Video generation feature is not yet implemented.
    """
    raise HTTPException(
        status_code=501,
        detail="Video generation not yet implemented"
    )


@agent_router.get("/status")
@agent_router.get("s/status")  # Alias for /agents/status
async def get_status(user_id: int = Depends(verify_token)):
    """
    Get real-time status of all AI agents.

    Returns:
        Detailed status for all agents including current tasks, queue length,
        last activity, error messages, and performance metrics
    """
    try:
        from services.AgentStatusService import AgentStatusService
        
        agent_service = AgentStatusService()
        result = agent_service.get_agent_status(user_id)
        
        logger.info(f"Retrieved enhanced agent status for user {user_id}")
        return result

    except Exception as e:
        logger.error(f"Get status error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get agent status")


@agent_router.get("/logs")
@agent_router.get("s/logs")  # Alias for /agents/logs
async def get_logs(
    user_id: int = Depends(verify_token),
    agent: Optional[str] = None,
    level: Optional[str] = None,
    time_range: Optional[str] = None,
    limit: int = 50
):
    """
    Get agent activity logs with filtering.

    Query Parameters:
        agent: Filter by agent name (research, writing, image, publishing)
        level: Filter by log level (info, warning, error)
        time_range: Time range filter (1h, 24h, 7d)
        limit: Maximum number of logs to return (default: 50)

    Returns:
        Paginated logs with total counts
    """
    try:
        from services.AgentLogsService import AgentLogsService
        
        # Validate parameters
        if agent and agent not in ["research", "writing", "image", "publishing"]:
            raise HTTPException(
                status_code=400,
                detail="Invalid agent. Must be one of: research, writing, image, publishing"
            )
        
        if level and level not in ["info", "warning", "error"]:
            raise HTTPException(
                status_code=400,
                detail="Invalid level. Must be one of: info, warning, error"
            )
        
        if time_range and time_range not in ["1h", "24h", "7d"]:
            raise HTTPException(
                status_code=400,
                detail="Invalid time_range. Must be one of: 1h, 24h, 7d"
            )
        
        logs_service = AgentLogsService()
        result = logs_service.get_logs(
            user_id=user_id,
            agent=agent,
            level=level,
            time_range=time_range,
            limit=limit
        )
        
        logger.info(f"Retrieved {result.get('filtered')} logs for user {user_id}")
        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get logs error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get agent logs")


@agent_router.get("/metrics")
@agent_router.get("s/metrics")  # Alias for /agents/metrics
async def get_metrics(user_id: int = Depends(verify_token)):
    """
    Get performance metrics for all agents.

    Returns:
        Performance metrics for each agent with trends and overall statistics
    """
    try:
        from services.AgentLogsService import AgentLogsService
        
        logs_service = AgentLogsService()
        result = logs_service.get_agent_metrics(user_id)
        
        logger.info(f"Retrieved agent metrics for user {user_id}")
        return result

    except Exception as e:
        logger.error(f"Get metrics error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get agent metrics")
