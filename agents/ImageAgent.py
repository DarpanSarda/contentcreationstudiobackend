"""
Image Generation Agent for AI-powered image creation
"""

import logging
import json
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime
from services.ContentService import ContentService
from services.LLMService import LLMService
from services.EmbeddingService import EmbeddingService
from utils.QdrantManager import QdrantManager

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

    def __init__(self):
        self.content_service = ContentService()
        self.llm_service = LLMService()
        self.embedding_service = EmbeddingService()
        self.qdrant_client = QdrantManager()
        self.collection_name = "image_embeddings"

        # Ensure collection exists
        self._ensure_collection()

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

    def _ensure_collection(self):
        """Ensure the image embeddings collection exists."""
        try:
            if not self.qdrant_client.collection_exists(self.collection_name):
                vector_size = self.embedding_service.get_dimension()
                self.qdrant_client.create_collection(
                    collection_name=self.collection_name,
                    vector_size=vector_size,
                    distance="Cosine"
                )
                logger.info(f"Created collection: {self.collection_name}")
        except Exception as e:
            logger.error(f"Error ensuring collection: {e}")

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
                num_images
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
        num_images: int
    ) -> Dict[str, Any]:
        """
        Generate images using AI image generation service.

        Note: This is a placeholder implementation. In production, integrate with:
        - Stable Diffusion API
        - DALL-E API
        - Midjourney API
        - Or other image generation services

        Args:
            prompt: Enhanced prompt
            style: Image style
            aspect_ratio: Aspect ratio
            negative_prompt: Negative prompt
            num_images: Number of images

        Returns:
            Dict with generated image URLs/data
        """
        try:
            # TODO: Replace with actual image generation API call
            # Example integration points:
            # - Stable Diffusion: replicate.com, stability.ai
            # - DALL-E: OpenAI API
            # - Midjourney: via API when available

            logger.warning("Image generation API not configured - returning placeholder data")

            # Placeholder response
            images = []
            for i in range(num_images):
                images.append({
                    "url": f"https://placeholder.com/image_{i+1}.jpg",
                    "seed": 12345 + i,
                    "width": self._get_dimensions(aspect_ratio)[0],
                    "height": self._get_dimensions(aspect_ratio)[1],
                    "format": "jpg"
                })

            return {
                "success": True,
                "images": images,
                "note": "Placeholder implementation - integrate with actual image generation API"
            }

        except Exception as e:
            logger.error(f"Error generating images: {e}")
            return {
                "success": False,
                "message": f"Failed to generate images: {str(e)}"
            }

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
            result = self.content_service.create_content(
                user_id=user_id,
                title=title,
                body=body,
                content_type="image",
                status="completed",
                metadata=metadata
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
        Store image embedding in Qdrant for semantic search.

        Args:
            image_data: Image data
            image_id: Image ID
            user_id: User ID

        Returns:
            True if successful
        """
        try:
            # Create text for embedding (prompts + style)
            text_to_embed = f"{image_data.get('original_prompt', '')} {image_data.get('enhanced_prompt', '')} {image_data.get('style', '')}"

            # Generate embedding
            embedding = self.embedding_service.embed_text(text_to_embed)

            # Prepare payload
            payload = {
                "image_id": image_id,
                "user_id": user_id,
                "original_prompt": image_data.get("original_prompt", ""),
                "style": image_data.get("style"),
                "aspect_ratio": image_data.get("aspect_ratio"),
                "num_images": image_data.get("num_images"),
                "created_at": image_data.get("generated_at")
            }

            # Store in Qdrant
            success = self.qdrant_client.insert_vector(
                collection_name=self.collection_name,
                vector_id=image_id,
                vector=embedding,
                payload=payload
            )

            if success:
                logger.info(f"Stored embedding for image {image_id}")
            else:
                logger.warning(f"Failed to store embedding for image {image_id}")

            return success

        except Exception as e:
            logger.error(f"Error storing embedding: {e}")
            return False

    def get_supported_styles(self) -> List[str]:
        """Get list of supported image styles."""
        return self.supported_styles

    def get_supported_ratios(self) -> List[str]:
        """Get list of supported aspect ratios."""
        return self.supported_ratios
