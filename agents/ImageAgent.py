"""
Image Generation Agent for AI-powered image creation using Google Imagen
"""

import logging
import json
import asyncio
import os
from typing import Dict, Any, List, Optional
from datetime import datetime
from pathlib import Path
from services.ContentService import ContentService
from services.LLMService import LLMService
from services.EmbeddingService import EmbeddingService
from services.GoogleImageService import GoogleImageService

logger = logging.getLogger(__name__)


class ImageGenerationAgent:
    """
    AI-powered image generation agent.

    Features:
    - Prompt enhancement using LLM
    - Image generation via API integration
    - Multiple style support
    - Metadata storage
    - Vector storage for semantic search
    """

    def __init__(self, google_api_key: Optional[str] = None):
        # Use ServiceManager for shared service instances
        from utils.ServiceManager import get_services
        services = get_services()
        
        self.content_service = services.content
        self.llm_service = services.llm
        self.embedding_service = services.embedding

        # Initialize Google Imagen service
        try:
            self.google_image = GoogleImageService(api_key=google_api_key)
            self.model_available = True
            logger.info("Google Imagen service initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize Google Imagen: {e}")
            self.google_image = None
            self.model_available = False

        # Image storage path
        self.image_dir = Path(os.getenv("IMAGE_STORAGE_PATH", "./generated_images"))
        self.image_dir.mkdir(parents=True, exist_ok=True)


        # Supported styles
        self.supported_styles = [
            "realistic",
            "artistic",
            "cartoon",
            "anime",
            "3d-render",
            "oil-painting",
            "watercolor",
            "sketch",
            "cyberpunk",
            "fantasy",
            "minimalist",
            "abstract"
        ]

        # Supported aspect ratios
        self.supported_ratios = [
            "1:1",    # Square
            "16:9",   # Landscape
            "9:16",   # Portrait
            "4:3",    # Standard
            "3:4"     # Vertical
        ]

    def _save_image(self, image, prompt: str, user_id: int, image_index: int = 0) -> str:
        """
        Save generated image to disk.

        Args:
            image: PIL Image object
            prompt: Original prompt
            user_id: User ID
            image_index: Index for multiple images

        Returns:
            Relative path to saved image
        """
        try:
            # Create user directory
            user_dir = self.image_dir / str(user_id)
            user_dir.mkdir(parents=True, exist_ok=True)

            # Generate filename with timestamp
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            # Sanitize prompt for filename (first 50 chars, alphanumeric only)
            safe_prompt = "".join(c if c.isalnum() else "_" for c in prompt[:50])
            filename = f"{timestamp}_{safe_prompt}_{image_index}.png"

            # Full path
            image_path = user_dir / filename

            # Save image
            image.save(image_path, format="PNG")

            # Return relative path from image_dir
            relative_path = str(image_path.relative_to(self.image_dir))

            logger.info(f"Saved image to: {relative_path}")
            return relative_path

        except Exception as e:
            logger.error(f"Error saving image: {e}")
            raise

    async def generate(self, user_id: int, options: Dict[str, Any]) -> Dict[str, Any]:
        """
        Main image generation function.

        Args:
            user_id: User ID
            options: Generation options:
                - prompt: Image description/prompt
                - style: Visual style (realistic, artistic, etc.)
                - aspect_ratio: Image aspect ratio (1:1, 16:9, etc.)
                - negative_prompt: What to avoid in the image
                - enhance_prompt: Whether to enhance prompt with LLM
                - num_images: Number of images to generate (1-4)

        Returns:
            Dict with success status, image_id, and image data
        """
        try:
            # Validate options
            validation_result = self._validate_options(options)
            if not validation_result.get("success"):
                return validation_result

            prompt = options.get("prompt", "")
            style = options.get("style", "realistic")
            aspect_ratio = options.get("aspect_ratio", "1:1")
            negative_prompt = options.get("negative_prompt", "")
            num_images = options.get("num_images", 1)

            logger.info(f"Starting image generation for user {user_id}: {prompt[:50]}...")

            # Step 1: Enhance prompt using LLM (optional)
            enhanced_prompt = prompt
            if options.get("enhance_prompt", True):
                logger.info("Enhancing prompt with LLM...")
                enhance_result = await self._enhance_prompt(prompt, style)
                if enhance_result.get("success"):
                    enhanced_prompt = enhance_result.get("enhanced_prompt")
                    logger.info(f"Enhanced prompt: {enhanced_prompt[:100]}...")

            # Step 2: Generate negative prompt if not provided
            if not negative_prompt:
                negative_prompt = self._get_default_negative_prompt(style)

            # Step 3: Generate image(s)
            logger.info(f"Generating {num_images} image(s)...")
            generation_result = await self._generate_images(
                enhanced_prompt,
                style,
                aspect_ratio,
                negative_prompt,
                num_images,
                user_id
            )

            if not generation_result.get("success"):
                return {
                    "success": False,
                    "error": "GENERATION_FAILED",
                    "message": generation_result.get("message", "Failed to generate images")
                }

            images = generation_result.get("images", [])
            logger.info(f"Generated {len(images)} image(s) successfully")

            # Step 4: Prepare image data
            image_data = {
                "original_prompt": prompt,
                "enhanced_prompt": enhanced_prompt,
                "negative_prompt": negative_prompt,
                "style": style,
                "aspect_ratio": aspect_ratio,
                "num_images": len(images),
                "images": images,
                "generated_at": datetime.utcnow().isoformat()
            }

            # Step 5: Save to database
            logger.info("Saving image data to database...")
            save_result = await self._save_image_data(image_data, user_id)
            if not save_result.get("success"):
                return {
                    "success": False,
                    "error": "SAVE_FAILED",
                    "message": save_result.get("message", "Failed to save image data")
                }

            image_id = save_result.get("image_id")
            logger.info(f"Image data saved with ID: {image_id}")

            # Step 6: Store embedding in Qdrant
            logger.info("Storing image embedding...")
            await self._store_embedding(image_data, image_id, user_id)

            logger.info(f"Image generation completed successfully: {image_id}")

            return {
                "success": True,
                "image_id": image_id,
                "image_data": image_data,
                "metadata": {
                    "num_images": len(images),
                    "prompt_enhanced": enhanced_prompt != prompt,
                    "style": style,
                    "aspect_ratio": aspect_ratio
                }
            }

        except Exception as e:
            logger.error(f"Error in image generation: {e}")
            return {
                "success": False,
                "error": "GENERATION_ERROR",
                "message": f"Failed to generate images: {str(e)}"
            }

    def _validate_options(self, options: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate generation options.

        Args:
            options: Options to validate

        Returns:
            Dict with success status and error message if invalid
        """
        # Check prompt
        prompt = options.get("prompt", "").strip()
        if not prompt:
            return {
                "success": False,
                "error": "EMPTY_PROMPT",
                "message": "Prompt cannot be empty"
            }

        if len(prompt) < 3:
            return {
                "success": False,
                "error": "PROMPT_TOO_SHORT",
                "message": "Prompt must be at least 3 characters long"
            }

        # Check style
        style = options.get("style", "realistic")
        if style not in self.supported_styles:
            return {
                "success": False,
                "error": "INVALID_STYLE",
                "message": f"Invalid style. Must be one of: {', '.join(self.supported_styles)}"
            }

        # Check aspect ratio
        aspect_ratio = options.get("aspect_ratio", "1:1")
        if aspect_ratio not in self.supported_ratios:
            return {
                "success": False,
                "error": "INVALID_ASPECT_RATIO",
                "message": f"Invalid aspect ratio. Must be one of: {', '.join(self.supported_ratios)}"
            }

        # Check num_images
        num_images = options.get("num_images", 1)
        if not isinstance(num_images, int) or num_images < 1 or num_images > 4:
            return {
                "success": False,
                "error": "INVALID_NUM_IMAGES",
                "message": "Number of images must be between 1 and 4"
            }

        return {"success": True}

    async def _enhance_prompt(self, prompt: str, style: str) -> Dict[str, Any]:
        """
        Enhance prompt using LLM for better image generation.

        Args:
            prompt: Original prompt
            style: Image style

        Returns:
            Dict with enhanced prompt
        """
        try:
            enhancement_prompt = f"""Enhance the following image generation prompt to be more detailed and descriptive for {style} style.

Original prompt: {prompt}

Requirements:
- Keep the core concept
- Add specific details about composition, lighting, colors, and atmosphere
- Make it more descriptive but concise (under 200 words)
- Optimize for AI image generation
- Match the {style} style

Return only the enhanced prompt, no explanations."""

            result = await self.llm_service.generate_content(
                prompt=enhancement_prompt,
                options={"temperature": 0.7, "max_tokens": 300}
            )

            if not result.get("success"):
                return {
                    "success": False,
                    "message": "Failed to enhance prompt"
                }

            enhanced_prompt = result.get("content", "").strip()

            return {
                "success": True,
                "enhanced_prompt": enhanced_prompt
            }

        except Exception as e:
            logger.error(f"Error enhancing prompt: {e}")
            return {
                "success": False,
                "message": f"Failed to enhance prompt: {str(e)}"
            }

    def _get_default_negative_prompt(self, style: str) -> str:
        """
        Get default negative prompt based on style.

        Args:
            style: Image style

        Returns:
            Default negative prompt
        """
        # Base negative prompt for all styles
        base = "blurry, low quality, distorted, deformed, ugly, bad anatomy"

        # Style-specific additions
        style_negatives = {
            "realistic": ", cartoon, anime, painting, drawing, artificial",
            "artistic": ", photo, photograph, realistic, low detail",
            "cartoon": ", realistic, photo, photograph, dark, gritty",
            "anime": ", realistic, western cartoon, 3d render",
            "3d-render": ", 2d, flat, hand-drawn, sketch",
            "oil-painting": ", digital, photo, realistic, modern",
            "watercolor": ", digital, sharp edges, high contrast",
            "sketch": ", colored, painted, finished, polished",
            "cyberpunk": ", natural, organic, traditional, medieval",
            "fantasy": ", modern, realistic, contemporary, urban",
            "minimalist": ", cluttered, complex, busy, detailed",
            "abstract": ", realistic, literal, representational"
        }

        return base + style_negatives.get(style, "")

    async def _generate_images(
        self,
        prompt: str,
        style: str,
        aspect_ratio: str,
        negative_prompt: str,
        num_images: int,
        user_id: int = 0
    ) -> Dict[str, Any]:
        """
        Generate images using Google Imagen.

        Args:
            prompt: Enhanced prompt
            style: Image style
            aspect_ratio: Aspect ratio
            negative_prompt: Negative prompt
            num_images: Number of images
            user_id: User ID for saving images

        Returns:
            Dict with generated image data
        """
        try:
            # Check if Google Imagen is available
            if not self.model_available or not self.google_image:
                return {
                    "success": False,
                    "message": "Google Imagen service not available. Please check GOOGLE_API_KEY."
                }

            # Add style-specific modifications to prompt
            styled_prompt = self._apply_style_to_prompt(prompt, style)

            logger.info(f"Generating {num_images} image(s) with Google Imagen: {styled_prompt[:100]}...")

            # Generate images using Google Imagen (without safety_filter parameter)
            result = await asyncio.to_thread(
                self.google_image.generate_images,
                prompt=styled_prompt,
                negative_prompt=negative_prompt,
                aspect_ratio=aspect_ratio,
                num_images=num_images
            )

            if not result.get("success"):
                logger.error(f"Imagen generation failed: {result.get('error')}")
                return {
                    "success": False,
                    "message": result.get("error", "Failed to generate images")
                }

            images = result.get("images", [])
            logger.info(f"Successfully generated {len(images)} images with Google Imagen")

            return {
                "success": True,
                "images": images
            }

        except Exception as e:
            logger.error(f"Error generating images with Imagen: {e}")
            return {
                "success": False,
                "message": f"Failed to generate images: {str(e)}"
            }

    def _apply_style_to_prompt(self, prompt: str, style: str) -> str:
        """
        Apply style-specific modifications to the prompt.

        Args:
            prompt: Original prompt
            style: Image style

        Returns:
            Modified prompt with style keywords
        """
        style_modifiers = {
            "realistic": "photorealistic, highly detailed, sharp focus, professional photography",
            "artistic": "artistic, creative, expressive, high quality art",
            "cartoon": "cartoon style, vibrant colors, clean lines, animation quality",
            "anime": "anime style, manga art, detailed anime illustration",
            "3d-render": "3d render, octane render, unreal engine, ray tracing",
            "oil-painting": "oil painting, classical art, brushstrokes, canvas texture",
            "watercolor": "watercolor painting, soft colors, paper texture, artistic",
            "sketch": "pencil sketch, hand-drawn, artistic linework, black and white",
            "cyberpunk": "cyberpunk style, neon lights, futuristic, dystopian, high tech",
            "fantasy": "fantasy art, magical, ethereal, high fantasy illustration",
            "minimalist": "minimalist design, simple, clean, modern aesthetic",
            "abstract": "abstract art, non-representational, creative, artistic expression"
        }

        modifier = style_modifiers.get(style, "")
        if modifier:
            return f"{prompt}, {modifier}"
        return prompt

    def _get_dimensions(self, aspect_ratio: str) -> tuple:
        """
        Get image dimensions based on aspect ratio.

        Args:
            aspect_ratio: Aspect ratio string

        Returns:
            Tuple of (width, height)
        """
        dimensions = {
            "1:1": (1024, 1024),
            "16:9": (1920, 1080),
            "9:16": (1080, 1920),
            "4:3": (1600, 1200),
            "3:4": (1200, 1600)
        }
        return dimensions.get(aspect_ratio, (1024, 1024))

    async def _save_image_data(
        self,
        image_data: Dict[str, Any],
        user_id: int
    ) -> Dict[str, Any]:
        """
        Save image data to database.

        Args:
            image_data: Image data to save
            user_id: User ID

        Returns:
            Dict with success status and image_id
        """
        try:
            # Prepare content for database
            title = f"Generated Image: {image_data.get('original_prompt', 'Untitled')[:80]}"
            body = json.dumps(image_data)

            # Create metadata
            metadata = {
                "style": image_data.get("style"),
                "aspect_ratio": image_data.get("aspect_ratio"),
                "num_images": image_data.get("num_images"),
                "prompt_enhanced": image_data.get("enhanced_prompt") != image_data.get("original_prompt")
            }

            # Save to database
            content_data = {
                "title" : title,
                "body": body,
                "content_type": "image",
                "status": "completed",
            }
            result = self.content_service.create_content(
                user_id=user_id,
                content_data=content_data,
            )

            if not result.get("success"):
                return {
                    "success": False,
                    "message": result.get("message", "Failed to save image data")
                }

            image_id = result.get("content_id")

            return {
                "success": True,
                "image_id": image_id
            }

        except Exception as e:
            logger.error(f"Error saving image data: {e}")
            return {
                "success": False,
                "message": f"Failed to save image data: {str(e)}"
            }

    async def _store_embedding(
        self,
        image_data: Dict[str, Any],
        image_id: int,
        user_id: int
    ) -> bool:
        """
        Store image embedding (DISABLED - Qdrant not currently used).
        Kept for future semantic search implementation.

        Args:
            image_data: Image data
            image_id: Image ID
            user_id: User ID

        Returns:
            True (no-op)
        """
        # Qdrant storage disabled - return success without storing
        logger.debug(f"Embedding storage skipped for image {image_id} (Qdrant disabled)")
        return True

    def get_supported_styles(self) -> List[str]:
        """Get list of supported image styles."""
        return self.supported_styles

    def get_supported_ratios(self) -> List[str]:
        """Get list of supported aspect ratios."""
        return self.supported_ratios
