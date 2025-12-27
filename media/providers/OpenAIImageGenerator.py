"""
OpenAI DALL-E Image Generator - DALL-E 3, DALL-E 2
"""

from media.base.BaseMediaGenerator import BaseMediaGenerator, MediaType
from typing import Dict, Any, Optional, List
import logging
import asyncio
import os
from pathlib import Path
from openai import AsyncOpenAI
import httpx

logger = logging.getLogger(__name__)


class OpenAIImageGenerator(BaseMediaGenerator):
    """OpenAI DALL-E image generator"""
    
    MODELS = {
        "dall-e-3": "dall-e-3",
        "dall-e-2": "dall-e-2"
    }
    
    def __init__(
        self,
        api_key: str = None,
        model: str = "dall-e-3",
        **kwargs
    ):
        if not api_key:
            api_key = os.getenv("OPENAI_API_KEY")
        
        super().__init__(api_key, model, **kwargs)
        
        if not self.api_key:
            raise ValueError("OpenAI API key is required")
        
        self.client = AsyncOpenAI(api_key=self.api_key)
        self.image_dir = Path("./generated_images/openai")
        self.image_dir.mkdir(parents=True, exist_ok=True)
    
    def _get_provider_name(self) -> str:
        return "OpenAI DALL-E"
    
    def _get_supported_media_types(self) -> List[MediaType]:
        return [MediaType.IMAGE]
    
    async def generate_image(
        self,
        prompt: str,
        negative_prompt: Optional[str] = None,
        width: int = 1024,
        height: int = 1024,
        num_images: int = 1,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate images using DALL-E"""
        try:
            # DALL-E 3 only supports 1 image per request
            if self.model == "dall-e-3":
                num_images = 1
            
            # DALL-E uses size parameter (1024x1024, 1792x1024, 1024x1792)
            size = f"{width}x{height}"
            if size not in ["1024x1024", "1792x1024", "1024x1792"]:
                size = "1024x1024"  # Default
            
            quality = kwargs.get("quality", "standard")  # standard or hd
            style = kwargs.get("style", "vivid")  # vivid or natural
            
            response = await self.client.images.generate(
                model=self.model,
                prompt=prompt,
                size=size,
                quality=quality,
                style=style if self.model == "dall-e-3" else None,
                n=num_images
            )
            
            images = []
            for idx, image_data in enumerate(response.data):
                # Download image
                image_url = image_data.url
                filename = f"dalle_{int(asyncio.get_event_loop().time())}_{idx}.png"
                filepath = self.image_dir / filename
                
                # Download and save
                async with httpx.AsyncClient() as client:
                    img_response = await client.get(image_url)
                    with open(filepath, "wb") as f:
                        f.write(img_response.content)
                
                images.append({
                    "url": f"/images/openai/{filename}",
                    "path": str(filepath),
                    "prompt": prompt,
                    "model": self.model,
                    "size": size
                })
            
            return self._format_image_success_response(images)
        
        except Exception as e:
            logger.error(f"OpenAI image generation error: {e}")
            return self._format_error_response(e, "GENERATION_ERROR")
    
    async def generate_video(self, *args, **kwargs) -> Dict[str, Any]:
        """DALL-E does not support video generation"""
        return self._format_error_response(
            Exception("Video generation not supported by DALL-E"),
            "UNSUPPORTED_MEDIA_TYPE"
        )
