"""
Google Imagen Generator - Gemini 2.5 Flash Image
Updated to conform to BaseMediaGenerator interface
"""

from media.base.BaseMediaGenerator import BaseMediaGenerator, MediaType
from typing import Dict, Any, Optional, List
import logging
import os
import time
from pathlib import Path
from google import genai
from google.genai import types

logger = logging.getLogger(__name__)


class GoogleImagenGenerator(BaseMediaGenerator):
    """Google Imagen (Gemini 2.5 Flash Image) generator"""
    
    MODELS = {
        "gemini-2.5-flash-image": "gemini-2.5-flash-image"
    }
    
    def __init__(
        self,
        api_key: str = None,
        model: str = "gemini-2.5-flash-image",
        **kwargs
    ):
        if not api_key:
            api_key = os.getenv("GOOGLE_API_KEY")
        
        super().__init__(api_key, model, **kwargs)
        
        if not self.api_key:
            raise ValueError("Google API key is required")
        
        self.client = genai.Client(api_key=self.api_key)
        self.image_dir = Path("./generated_images/google")
        self.image_dir.mkdir(parents=True, exist_ok=True)
    
    def _get_provider_name(self) -> str:
        return "Google Imagen"
    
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
        """Generate images using Google Imagen"""
        try:
            # Build full prompt
            full_prompt = prompt
            if negative_prompt:
                full_prompt += f" . Avoid: {negative_prompt}"
            
            # Determine aspect ratio
            aspect_ratio = self._get_aspect_ratio(width, height)
            
            images_data = []
            
            # Generate requested number of images
            for i in range(num_images):
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=[full_prompt],
                    config=types.GenerateContentConfig(
                        response_modalities=["IMAGE"],
                        image_config=types.ImageConfig(
                            aspect_ratio=aspect_ratio
                        )
                    )
                )
                
                # Extract image from response
                image_found = False
                for part in response.parts:
                    if part.inline_data:
                        generated_image = part.as_image()
                        filename = self._save_image(generated_image, prompt, i)
                        
                        images_data.append({
                            "url": f"/images/google/{filename}",
                            "path": str(self.image_dir / filename),
                            "prompt": prompt,
                            "aspect_ratio": aspect_ratio,
                            "model": self.model
                        })
                        image_found = True
                
                if not image_found:
                    logger.warning(f"No image data found in response for image {i}")
            
            if not images_data:
                return self._format_error_response(
                    Exception("No images were generated"),
                    "GENERATION_ERROR"
                )
            
            return self._format_image_success_response(images_data)
        
        except Exception as e:
            logger.error(f"Google Imagen generation error: {e}")
            return self._format_error_response(e, "GENERATION_ERROR")
    
    async def generate_video(self, *args, **kwargs) -> Dict[str, Any]:
        """Google Imagen does not support video generation"""
        return self._format_error_response(
            Exception("Video generation not supported by Google Imagen"),
            "UNSUPPORTED_MEDIA_TYPE"
        )
    
    def _save_image(self, image, prompt: str, index: int) -> str:
        """Save PIL image to disk"""
        timestamp = int(time.time())
        filename = f"google_{timestamp}_{index}.png"
        filepath = self.image_dir / filename
        image.save(filepath)
        return filename
    
    def _get_aspect_ratio(self, width: int, height: int) -> str:
        """Convert dimensions to aspect ratio string"""
        ratio = width / height
        
        if abs(ratio - 1.0) < 0.1:
            return "1:1"
        elif abs(ratio - 16/9) < 0.1:
            return "16:9"
        elif abs(ratio - 9/16) < 0.1:
            return "9:16"
        elif abs(ratio - 4/3) < 0.1:
            return "4:3"
        elif abs(ratio - 3/4) < 0.1:
            return "3:4"
        else:
            return "1:1"  # Default
