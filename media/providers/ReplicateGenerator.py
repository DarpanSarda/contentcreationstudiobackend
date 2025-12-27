"""
Replicate Generator - Multiple image and video models via Replicate API
"""

from media.base.BaseMediaGenerator import BaseMediaGenerator, MediaType
from typing import Dict, Any, Optional, List
import logging
import os
import time
from pathlib import Path
import httpx
import asyncio

logger = logging.getLogger(__name__)


class ReplicateGenerator(BaseMediaGenerator):
    """Replicate multi-model generator for images and videos"""
    
    IMAGE_MODELS = {
        "flux-schnell": "black-forest-labs/flux-schnell",
        "flux-dev": "black-forest-labs/flux-dev",
        "sdxl": "stability-ai/sdxl",
        "playground-v2.5": "playgroundai/playground-v2.5-1024px-aesthetic"
    }
    
    VIDEO_MODELS = {
        "animatediff": "lucataco/animatediff",
        "zeroscope": "anotherjesse/zeroscope-v2-xl"
    }
    
    BASE_URL = "https://api.replicate.com/v1"
    
    def __init__(
        self,
        api_key: str = None,
        model: str = "flux-schnell",
        **kwargs
    ):
        if not api_key:
            api_key = os.getenv("REPLICATE_API_TOKEN")
        
        super().__init__(api_key, model, **kwargs)
        
        if not self.api_key:
            raise ValueError("Replicate API token is required")
        
        self.image_dir = Path("./generated_images/replicate")
        self.video_dir = Path("./generated_videos/replicate")
        self.image_dir.mkdir(parents=True, exist_ok=True)
        self.video_dir.mkdir(parents=True, exist_ok=True)
        
        # Determine if model is for image or video
        self.is_video_model = model in self.VIDEO_MODELS
        self.full_model_name = self.VIDEO_MODELS.get(model) or self.IMAGE_MODELS.get(model, model)
    
    def _get_provider_name(self) -> str:
        return "Replicate"
    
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
        """Generate images using Replicate"""
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                headers = {
                    "Authorization": f"Token {self.api_key}",
                    "Content-Type": "application/json"
                }
                
                # Prepare input based on model
                input_data = {
                    "prompt": prompt,
                    "width": width,
                    "height": height,
                    "num_outputs": num_images
                }
                
                if negative_prompt:
                    input_data["negative_prompt"] = negative_prompt
                
                # Add model-specific parameters
                if "num_inference_steps" in kwargs:
                    input_data["num_inference_steps"] = kwargs["num_inference_steps"]
                if "guidance_scale" in kwargs:
                    input_data["guidance_scale"] = kwargs["guidance_scale"]
                
                # Create prediction
                response = await client.post(
                    f"{self.BASE_URL}/predictions",
                    headers=headers,
                    json={
                        "version": self.full_model_name,
                        "input": input_data
                    }
                )
                
                if response.status_code != 201:
                    return self._format_error_response(
                        Exception(f"Replicate API error: {response.text}"),
                        "API_ERROR"
                    )
                
                prediction = response.json()
                prediction_id = prediction["id"]
                
                # Poll for completion
                output_urls = await self._poll_prediction(client, prediction_id, headers)
                
                if not output_urls:
                    return self._format_error_response(
                        Exception("Prediction timed out or failed"),
                        "TIMEOUT_ERROR"
                    )
                
                # Download images
                images = []
                for idx, url in enumerate(output_urls):
                    filename = f"replicate_{int(time.time())}_{idx}.png"
                    filepath = self.image_dir / filename
                    
                    img_response = await client.get(url)
                    with open(filepath, "wb") as f:
                        f.write(img_response.content)
                    
                    images.append({
                        "url": f"/images/replicate/{filename}",
                        "path": str(filepath),
                        "prompt": prompt,
                        "model": self.model,
                        "size": f"{width}x{height}"
                    })
                
                return self._format_image_success_response(images)
        
        except Exception as e:
            logger.error(f"Replicate image generation error: {e}")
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
        """Generate video using Replicate"""
        try:
            async with httpx.AsyncClient(timeout=180.0) as client:
                headers = {
                    "Authorization": f"Token {self.api_key}",
                    "Content-Type": "application/json"
                }
                
                input_data = {
                    "prompt": prompt,
                    "num_frames": duration * fps,
                    "fps": fps
                }
                
                # Create prediction
                response = await client.post(
                    f"{self.BASE_URL}/predictions",
                    headers=headers,
                    json={
                        "version": self.full_model_name,
                        "input": input_data
                    }
                )
                
                if response.status_code != 201:
                    return self._format_error_response(
                        Exception(f"Replicate API error: {response.text}"),
                        "API_ERROR"
                    )
                
                prediction = response.json()
                prediction_id = prediction["id"]
                
                # Poll for completion
                output_urls = await self._poll_prediction(client, prediction_id, headers)
                
                if not output_urls or len(output_urls) == 0:
                    return self._format_error_response(
                        Exception("Video generation failed"),
                        "GENERATION_ERROR"
                    )
                
                # Download video
                video_url = output_urls[0] if isinstance(output_urls, list) else output_urls
                filename = f"replicate_video_{int(time.time())}.mp4"
                filepath = self.video_dir / filename
                
                video_response = await client.get(video_url)
                with open(filepath, "wb") as f:
                    f.write(video_response.content)
                
                video = {
                    "url": f"/videos/replicate/{filename}",
                    "path": str(filepath),
                    "prompt": prompt,
                    "duration": duration,
                    "model": self.model,
                    "fps": fps
                }
                
                return self._format_video_success_response(video)
        
        except Exception as e:
            logger.error(f"Replicate video generation error: {e}")
            return self._format_error_response(e, "GENERATION_ERROR")
    
    async def _poll_prediction(
        self,
        client: httpx.AsyncClient,
        prediction_id: str,
        headers: dict,
        max_attempts: int = 60
    ) -> Optional[List[str]]:
        """Poll for prediction completion"""
        for _ in range(max_attempts):
            await asyncio.sleep(2)
            
            response = await client.get(
                f"{self.BASE_URL}/predictions/{prediction_id}",
                headers=headers
            )
            
            if response.status_code == 200:
                prediction = response.json()
                status = prediction.get("status")
                
                if status == "succeeded":
                    return prediction.get("output")
                elif status == "failed":
                    logger.error(f"Prediction failed: {prediction.get('error')}")
                    return None
                # Continue polling if status is "starting" or "processing"
            else:
                logger.error(f"Poll error: {response.text}")
                return None
        
        return None
