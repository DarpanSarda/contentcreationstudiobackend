from huggingface_hub import InferenceClient
import os
import logging

logger = logging.getLogger(__name__)

class ImageService:
    """
    Image generation service using Hugging Face Inference API
    """
    
    def __init__(self):
        self.hf_token = os.getenv("HUGGINGFACE_API_TOKEN")
        self.client = InferenceClient(token=self.hf_token)
        
        self.model = "stabilityai/stable-diffusion-2-1"

    def generate_image(self, prompt, height, width, negative_prompt):
        """
        Generate an image from a prompt using Hugging Face Inference API
        """
        try:
        
            logger.info(f"Generating image for prompt: {prompt[:100]}...")
            image = self.client.text_to_image(
                prompt=prompt,
                height=height,
                width=width,
                negative_prompt=negative_prompt,
                num_inference_steps=30,
                guidance_scale=6
            )
            image_path = self._save_image(image, prompt)
            
            logger.info(f"Image generated successfully: {image_path}")
            
            return {
                "success": True,
                "image_path": image_path,
                "image": image,
                "prompt": prompt,
                "model": self.model
            }
        except Exception as e:
            logger.error(f"Error generating image: {e}")
            return None

    def _save_image(self, image, prompt):
        """Save image to disk"""
        import uuid
        from pathlib import Path
        
        # Create images directory
        images_dir = Path("generated_images")
        images_dir.mkdir(exist_ok=True)
        
        # Generate filename
        image_id = str(uuid.uuid4())[:8]
        safe_prompt = "".join(c for c in prompt[:30] if c.isalnum() or c in (' ', '-', '_')).strip()
        filename = f"{image_id}_{safe_prompt}.png"
        filepath = images_dir / filename
        
        # Save image
        image.save(filepath)
        
        return str(filepath)


_image_service = None

def get_image_service():
    """Get or create image service instance"""
    global _image_service
    if _image_service is None:
        _image_service = ImageService()
    return _image_service