"""
Media Manager - Unified interface for all media generation providers
Manages provider selection for image and video generation
"""

from typing import Dict, Any, Optional
from media.MediaFactory import MediaFactory
from media.base.BaseMediaGenerator import BaseMediaGenerator, MediaType
import logging
import os

logger = logging.getLogger(__name__)


class MediaManager:
    """
    Unified media manager that handles multiple providers.
    Supports both image and video generation.
    """
    
    def __init__(
        self,
        provider: str = "stability",
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        **kwargs
    ):
        """
        Initialize Media Manager with specified provider.
        
        Args:
            provider: Provider name (openai, stability, google, replicate, runway)
            model: Model name (uses provider default if not specified)
            api_key: API key (uses env var if not specified)
            **kwargs: Additional provider-specific parameters
        """
        self.provider_name = provider
        self.model_name = model
        
        # Create provider client using factory
        try:
            self.generator = MediaFactory.create(
                provider=provider,
                model=model,
                api_key=api_key,
                **kwargs
            )
            logger.info(
                f"MediaManager initialized with provider: {provider}, "
                f"model: {self.generator.model}"
            )
        except Exception as e:
            logger.error(f"Failed to initialize MediaManager: {e}")
            raise
    
    async def generate_image(
        self,
        prompt: str,
        negative_prompt: Optional[str] = None,
        width: int = 1024,
        height: int = 1024,
        num_images: int = 1,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate images using current provider.
        
        Args:
            prompt: Text description of desired image
            negative_prompt: What to avoid in the image
            width: Image width in pixels
            height: Image height in pixels
            num_images: Number of images to generate
            **kwargs: Provider-specific parameters
        
        Returns:
            dict: Standardized response with images or error
        """
        if not self.generator.supports_media_type(MediaType.IMAGE):
            return {
                "success": False,
                "provider": self.provider_name,
                "error": "UNSUPPORTED_MEDIA_TYPE",
                "message": f"{self.provider_name} does not support image generation"
            }
        
        return await self.generator.generate_image(
            prompt=prompt,
            negative_prompt=negative_prompt,
            width=width,
            height=height,
            num_images=num_images,
            **kwargs
        )
    
    async def generate_video(
        self,
        prompt: str,
        duration: int = 4,
        fps: int = 24,
        width: int = 1024,
        height: int = 576,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate video using current provider.
        
        Args:
            prompt: Text description of desired video
            duration: Video duration in seconds
            fps: Frames per second
            width: Video width in pixels
            height: Video height in pixels
            **kwargs: Provider-specific parameters
        
        Returns:
            dict: Standardized response with video or error
        """
        if not self.generator.supports_media_type(MediaType.VIDEO):
            return {
                "success": False,
                "provider": self.provider_name,
                "error": "UNSUPPORTED_MEDIA_TYPE",
                "message": f"{self.provider_name} does not support video generation"
            }
        
        return await self.generator.generate_video(
            prompt=prompt,
            duration=duration,
            fps=fps,
            width=width,
            height=height,
            **kwargs
        )
    
    def get_provider_info(self) -> Dict[str, Any]:
        """Get information about current provider"""
        return {
            "provider": self.provider_name,
            "model": self.generator.model,
            "supported_media_types": [mt.value for mt in self.generator.supported_media_types]
        }
    
    @staticmethod
    def get_available_providers() -> list:
        """Get list of all available providers"""
        return MediaFactory.get_available_providers()
    
    @staticmethod
    def get_providers_for_media_type(media_type: str) -> list:
        """Get providers that support a specific media type"""
        mt = MediaType.IMAGE if media_type.lower() == "image" else MediaType.VIDEO
        return MediaFactory.get_providers_for_media_type(mt)
