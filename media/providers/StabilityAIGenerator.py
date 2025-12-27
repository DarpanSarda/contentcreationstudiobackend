"""
Stability AI Media Generator - Images (SDXL, SD 3) and Video (SVD)
"""

from media.base.BaseMediaGenerator import BaseMediaGenerator, MediaType
from typing import Dict, Any, Optional, List
import logging
import os
import base64
from pathlib import Path
import httpx
import asyncio

logger = logging.getLogger(__name__)


class StabilityAIGenerator(BaseMediaGenerator):
    """Stability AI generator for images and videos"""
    
    IMAGE_MODELS = {
        "sd3-large": "sd3-large",
        "sd3-large-turbo": "sd3-large-turbo",
        "sd3-medium": "sd3-medium",
        "sdxl-1.0": "stable-diffusion-xl-1024-v1-0"
    }
    
    VIDEO_MODELS = {
        "svd": "stable-video-diffusion-img2vid-xt",
        "svd-xt": "stable-video-diffusion-img2vid-xt-1-1"
    }
    
    BASE_URL = "https://api.stability.ai/v2beta"
    
    def __init__(
        self,
        api_key: str = None,
        model: str = "sd3-large-turbo",
        **kwargs
    ):
        if not api_key:
            api_key = os.getenv("STABILITY_API_KEY")
        
        super().__init__(api_key, model, **kwargs)
        
        if not self.api_key:
            raise ValueError("Stability AI API key is required")
        
        self.image_dir = Path("./generated_images/stability")
        self.video_dir = Path("./generated_videos/stability")
        self.image_dir.mkdir(parents=True, exist_ok=True)
        self.video_dir.mkdir(parents=True, exist_ok=True)
    
    def _get_provider_name(self) -> str:
        return "Stability AI"
    
    def _get_supported_media_types(self) -> List[MediaType]:
        return [MediaType.IMAGE, MediaType.VIDEO]
    
    async def generate_image(
        self,
        prompt: str,
        negative_prompt: Optional[str] = None,
        width: int = 1024,
        height: int = 1024,
        num_images: int = 1,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate images using Stability AI"""
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                # Prepare request
                form_data = {
                    "prompt": prompt,
                    "output_format": "png",
                    "aspect_ratio": self._get_aspect_ratio(width, height)
                }
                
                if negative_prompt:
                    form_data["negative_prompt"] = negative_prompt
                
                # Add optional parameters
                if "cfg_scale" in kwargs:
                    form_data["cfg_scale"] = kwargs["cfg_scale"]
                if "steps" in kwargs:
                    form_data["steps"] = kwargs["steps"]
                if "seed" in kwargs:
                    form_data["seed"] = kwargs["seed"]
                
                headers = {
                    "Authorization": f"Bearer {self.api_key}",
                    "Accept": "image/*"
                }
                
                images = []
                
                # Generate requested number of images
                for i in range(num_images):
                    response = await client.post(
                        f"{self.BASE_URL}/stable-image/generate/{self.model}",
                        headers=headers,
                        files={"none": ''},
                        data=form_data
                    )
                    
                    if response.status_code == 200:
                        # Save image
                        filename = f"stability_{int(asyncio.get_event_loop().time())}_{i}.png"
                        filepath = self.image_dir / filename
                        
                        with open(filepath, "wb") as f:
                            f.write(response.content)
                        
                        images.append({
                            "url": f"/images/stability/{filename}",
                            "path": str(filepath),
                            "prompt": prompt,
                            "model": self.model,
                            "size": f"{width}x{height}"
                        })
                    else:
                        logger.error(f"Stability AI error: {response.text}")
                        return self._format_error_response(
                            Exception(response.text),
                            "API_ERROR"
                        )
                
                return self._format_image_success_response(images)
        
        except Exception as e:
            logger.error(f"Stability AI image generation error: {e}")
            return self._format_error_response(e, "GENERATION_ERROR")
    
    async def generate_video(
        self,
        prompt: str,
        duration: int = 4,
        fps: int = 24,
        width: int = 1024,
        height: int = 576,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate video using Stability AI SVD"""
        try:
            # SVD requires an input image, so we generate one first
            image_result = await self.generate_image(
                prompt=prompt,
                width=width,
                height=height,
                num_images=1
            )
            
            if not image_result["success"]:
                return image_result
            
            # Use the generated image for video
            input_image_path = image_result["images"][0]["path"]
            
            async with httpx.AsyncClient(timeout=120.0) as client:
                with open(input_image_path, "rb") as f:
                    image_data = f.read()
                
                files = {
                    "image": ("image.png", image_data, "image/png")
                }
                
                data = {
                    "seed": kwargs.get("seed", 0),
                    "cfg_scale": kwargs.get("cfg_scale", 1.8),
                    "motion_bucket_id": kwargs.get("motion_bucket_id", 127)
                }
                
                headers = {
                    "Authorization": f"Bearer {self.api_key}"
                }
                
                response = await client.post(
                    f"{self.BASE_URL}/image-to-video",
                    headers=headers,
                    files=files,
                    data=data
                )
                
                if response.status_code == 200:
                    result = response.json()
                    generation_id = result.get("id")
                    
                    # Poll for completion
                    video_data = await self._poll_video_generation(client, generation_id)
                    
                    if video_data:
                        filename = f"stability_video_{int(asyncio.get_event_loop().time())}.mp4"
                        filepath = self.video_dir / filename
                        
                        with open(filepath, "wb") as f:
                            f.write(video_data)
                        
                        video = {
                            "url": f"/videos/stability/{filename}",
                            "path": str(filepath),
                            "prompt": prompt,
                            "duration": duration,
                            "model": "svd",
                            "fps": fps
                        }
                        
                        return self._format_video_success_response(video)
                    else:
                        return self._format_error_response(
                            Exception("Video generation timed out"),
                            "TIMEOUT_ERROR"
                        )
                else:
                    return self._format_error_response(
                        Exception(response.text),
                        "API_ERROR"
                    )
        
        except Exception as e:
            logger.error(f"Stability AI video generation error: {e}")
            return self._format_error_response(e, "GENERATION_ERROR")
    
    async def _poll_video_generation(self, client: httpx.AsyncClient, generation_id: str, max_attempts: int = 60) -> Optional[bytes]:
        """Poll for video generation completion"""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "video/*"
        }
        
        for _ in range(max_attempts):
            await asyncio.sleep(10)  # Wait 10 seconds between polls
            
            response = await client.get(
                f"{self.BASE_URL}/image-to-video/result/{generation_id}",
                headers=headers
            )
            
            if response.status_code == 200:
                return response.content
            elif response.status_code == 202:
                continue  # Still processing
            else:
                logger.error(f"Video poll error: {response.text}")
                return None
        
        return None
    
    def _get_aspect_ratio(self, width: int, height: int) -> str:
        """Convert dimensions to aspect ratio string"""
        ratio = width / height
        
        if abs(ratio - 1.0) < 0.1:
            return "1:1"
        elif abs(ratio - 16/9) < 0.1:
            return "16:9"
        elif abs(ratio - 21/9) < 0.1:
            return "21:9"
        elif abs(ratio - 9/16) < 0.1:
            return "9:16"
        elif abs(ratio - 9/21) < 0.1:
            return "9:21"
        else:
            return "1:1"  # Default
