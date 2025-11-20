
import logging
from typing import Dict, Any, List
from services.ImageService import get_image_service
from services.ContentService import ContentService

logger = logging.getLogger(__name__)

class ImageGenerationAgent:
    """
    Image Agent for generating images for content
    """
    
    def __init__(self):
        self.image_service = get_image_service()
        self.content_service = ContentService()
    
    async def generate_images_for_content(
        self,
        content_id: int,
        user_id: int,
        prompt: str,
        negative_prompt: str,
        height: int,
        width: int,
        number_of_images: int
    ) -> Dict[str, Any]:
        """
        Generate images for content.
        
        Args:
            content_id: Content ID
            user_id: User ID
            image_requirements: List of image descriptions
                                If None, will analyze content and generate requirements
        
        Returns:
            dict: Generated images with metadata
        """
        try:
            logger.info(f"Generating images for content_id: {content_id}")
            
            # Get content
            content = self.content_service.get_content_by_id(content_id)
            if not content:
                return {
                    "success": False,
                    "error": "CONTENT_NOT_FOUND",
                    "message": "Content not found"
                }
            
            
            
            # Generate images
            generated_images = []
            
            for i in range(number_of_images):
                result = await self.image_service.generate_image(
                    prompt=prompt,
                    height=height,
                    width=width,
                    negative_prompt=negative_prompt
                )
                
                if result.get("success"):
                    generated_images.append({
                        "requirement": result.get("prompt"),
                        "image_path": result.get("image_path"),
                        "index": i
                    })
                else:
                    logger.warning(f"Failed to generate image: {prompt}")
            
            logger.info(f"Successfully generated {len(generated_images)} images")
            
            return {
                "success": True,
                "content_id": content_id,
                "images": generated_images,
                "total_generated": len(generated_images),
                "total_requested": len(number_of_images)
            }
            
        except Exception as e:
            logger.error(f"Error in image generation: {e}")
            return {
                "success": False,
                "error": "IMAGE_GENERATION_ERROR",
                "message": str(e)
            }