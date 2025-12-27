import os
import logging
import time
from typing import Optional, Dict, Any
from pathlib import Path
from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

class GoogleImageService:
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv('GOOGLE_API_KEY')
        if not self.api_key:
            raise ValueError("GOOGLE_API_KEY not found.")
        
        self.client = genai.Client(api_key=self.api_key)
        self.image_dir = Path("./generated_images")
        self.image_dir.mkdir(parents=True, exist_ok=True)
        logger.info("Service initialized for Nano Banana (Gemini 2.5 Flash Image)")

    def generate_images(
        self,
        prompt: str,
        negative_prompt: Optional[str] = None,
        aspect_ratio: str = "1:1",
        num_images: int = 1,
    ) -> Dict[str, Any]:
        try:
            # 1. Nano Banana requires the 'generate_content' method
            # 2. You must specify response_modalities=["IMAGE"]
            full_prompt = prompt
            if negative_prompt:
                full_prompt += f" . Avoid: {negative_prompt}"

            images_data = []

            # Loop because current Gemini models typically generate 1 candidate per call
            for i in range(num_images):
                response = self.client.models.generate_content(
                    model='gemini-2.5-flash-image',
                    contents=[full_prompt],
                    config=types.GenerateContentConfig(
                        response_modalities=["IMAGE"],
                        image_config=types.ImageConfig(
                            aspect_ratio=aspect_ratio
                        )
                    )
                )

                # Extract image from the response parts
                image_found = False
                for part in response.parts:
                    if part.inline_data:
                        # The SDK provides a helper to convert bytes to a PIL Image
                        generated_image = part.as_image() 
                        filename = self._save_image(generated_image, prompt, i)
                        
                        images_data.append({
                            "url": f"/images/{filename}",
                            "path": filename,
                            "prompt": prompt,
                            "aspect_ratio": aspect_ratio,
                            "model": "gemini-2.5-flash-image"
                        })
                        image_found = True
                
                if not image_found:
                    logger.warning(f"No image data found in response for part {i}")

            return {
                "success": len(images_data) > 0,
                "images": images_data,
                "error": None if images_data else "No images were generated"
            }

        except Exception as e:
            logger.error(f"Generation failed: {e}")
            return {"success": False, "error": str(e), "images": []}

    def _save_image(self, image, prompt, index):
        timestamp = int(time.time())
        filename = f"banana_{index}_{timestamp}.png"
        filepath = self.image_dir / filename
        image.save(filepath)
        return filename