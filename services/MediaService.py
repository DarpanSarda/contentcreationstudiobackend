"""
Media Service with Multi-Provider Fallback Support
Automatically falls back to next provider if primary fails
"""

import logging
import os
from typing import Optional, Dict, Any
from media.MediaManager import MediaManager
from utils.ProviderPriorityManager import ProviderPriorityManager

logger = logging.getLogger(__name__)


class MediaService:
    """
    Media Service with multi-provider support and automatic fallback.
    Supports: OpenAI DALL-E, Stability AI, Google Imagen, Replicate
    """

    def __init__(
        self,
        provider: str = None,
        model: str = None,
        user_id: int = None
    ):
        """
        Initialize Media Service with specified provider.

        Args:
            provider: Provider name (openai, stability, google, replicate)
                     If None or 'auto', uses priority-based fallback
            model: Model name (uses provider default if not specified)
            user_id: User ID for priority-based fallback
        """
        self.user_id = user_id
        self.preferred_provider = provider
        self.model = model
        self.manager = None
        
        # If specific provider requested, initialize it
        if provider and provider != 'auto':
            try:
                self.manager = MediaManager(
                    provider=provider,
                    model=model
                )
                
                provider_info = self.manager.get_provider_info()
                logger.info(
                    f"MediaService initialized with {provider_info['provider']} "
                    f"using model: {provider_info['model']}"
                )
            except Exception as e:
                logger.error(f"Failed to initialize MediaService with {provider}: {e}")
                raise

    async def generate_image_with_fallback(
        self,
        prompt: str,
        negative_prompt: Optional[str] = None,
        width: int = 1024,
        height: int = 1024,
        num_images: int = 1,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate images with automatic fallback to next provider if primary fails.
        
        Args:
            prompt: Text description of desired image
            negative_prompt: What to avoid in the image
            width: Image width in pixels
            height: Image height in pixels
            num_images: Number of images to generate
            **kwargs: Provider-specific parameters
        
        Returns:
            dict: Generated images with metadata including which provider was used
        """
        if not prompt or not prompt.strip():
            return {
                "success": False,
                "error": "EMPTY_PROMPT",
                "message": "Prompt cannot be empty",
                "images": []
            }

        # If specific provider requested (not auto), use it without fallback
        if self.preferred_provider and self.preferred_provider != 'auto':
            return await self._generate_image_with_provider(
                self.manager,
                prompt,
                negative_prompt,
                width,
                height,
                num_images,
                self.preferred_provider,
                **kwargs
            )
        
        # Auto mode: Try providers in priority order
        if not self.user_id:
            return {
                "success": False,
                "error": "NO_USER_ID",
                "message": "User ID required for automatic provider selection",
                "images": []
            }
        
        # Get providers sorted by priority
        providers = ProviderPriorityManager.get_providers_by_priority(
            self.user_id,
            'image',
            include_keys=True
        )
        
        if not providers:
            return {
                "success": False,
                "error": "NO_PROVIDERS",
                "message": "No image providers configured. Please add API keys in settings.",
                "images": []
            }
        
        # Try each provider in priority order
        last_error = None
        for idx, provider_data in enumerate(providers):
            provider_name = provider_data['provider']
            
            try:
                logger.info(f"Trying image provider: {provider_name} (priority {provider_data['priority']})")
                
                # Initialize manager for this provider
                manager = MediaManager(
                    provider=provider_name,
                    model=self.model
                )
                
                # Try to generate
                result = await self._generate_image_with_provider(
                    manager,
                    prompt,
                    negative_prompt,
                    width,
                    height,
                    num_images,
                    provider_name,
                    **kwargs
                )
                
                if result.get("success"):
                    # Add fallback metadata
                    result["fallback_count"] = idx
                    result["provider_used"] = provider_name
                    result["total_providers_tried"] = idx + 1
                    
                    if idx > 0:
                        logger.info(f"Successfully fell back to {provider_name} after {idx} failures")
                    
                    return result
                else:
                    last_error = result.get("message", "Unknown error")
                    logger.warning(f"Provider {provider_name} failed: {last_error}")
                    continue
            
            except Exception as e:
                last_error = str(e)
                logger.warning(f"Provider {provider_name} failed with exception: {e}")
                continue
        
        # All providers failed
        logger.error(f"All {len(providers)} image providers failed. Last error: {last_error}")
        return {
            "success": False,
            "error": "ALL_PROVIDERS_FAILED",
            "message": f"All {len(providers)} configured providers failed. Last error: {last_error}",
            "images": [],
            "providers_tried": [p['provider'] for p in providers],
            "total_providers_tried": len(providers)
        }

    async def generate_video_with_fallback(
        self,
        prompt: str,
        duration: int = 4,
        fps: int = 24,
        width: int = 1024,
        height: int = 576,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate video with automatic fallback to next provider if primary fails.
        """
        if not prompt or not prompt.strip():
            return {
                "success": False,
                "error": "EMPTY_PROMPT",
                "message": "Prompt cannot be empty",
                "video": None
            }

        # If specific provider requested (not auto), use it without fallback
        if self.preferred_provider and self.preferred_provider != 'auto':
            return await self._generate_video_with_provider(
                self.manager,
                prompt,
                duration,
                fps,
                width,
                height,
                self.preferred_provider,
                **kwargs
            )
        
        # Auto mode: Try providers in priority order
        if not self.user_id:
            return {
                "success": False,
                "error": "NO_USER_ID",
                "message": "User ID required for automatic provider selection",
                "video": None
            }
        
        # Get providers sorted by priority
        providers = ProviderPriorityManager.get_providers_by_priority(
            self.user_id,
            'video',
            include_keys=True
        )
        
        if not providers:
            return {
                "success": False,
                "error": "NO_PROVIDERS",
                "message": "No video providers configured. Please add API keys in settings.",
                "video": None
            }
        
        # Try each provider in priority order
        last_error = None
        for idx, provider_data in enumerate(providers):
            provider_name = provider_data['provider']
            
            try:
                logger.info(f"Trying video provider: {provider_name} (priority {provider_data['priority']})")
                
                manager = MediaManager(
                    provider=provider_name,
                    model=self.model
                )
                
                result = await self._generate_video_with_provider(
                    manager,
                    prompt,
                    duration,
                    fps,
                    width,
                    height,
                    provider_name,
                    **kwargs
                )
                
                if result.get("success"):
                    result["fallback_count"] = idx
                    result["provider_used"] = provider_name
                    result["total_providers_tried"] = idx + 1
                    
                    if idx > 0:
                        logger.info(f"Successfully fell back to {provider_name} after {idx} failures")
                    
                    return result
                else:
                    last_error = result.get("message", "Unknown error")
                    logger.warning(f"Provider {provider_name} failed: {last_error}")
                    continue
            
            except Exception as e:
                last_error = str(e)
                logger.warning(f"Provider {provider_name} failed with exception: {e}")
                continue
        
        # All providers failed
        logger.error(f"All {len(providers)} video providers failed. Last error: {last_error}")
        return {
            "success": False,
            "error": "ALL_PROVIDERS_FAILED",
            "message": f"All {len(providers)} configured providers failed. Last error: {last_error}",
            "video": None,
            "providers_tried": [p['provider'] for p in providers],
            "total_providers_tried": len(providers)
        }

    async def _generate_image_with_provider(
        self,
        manager: MediaManager,
        prompt: str,
        negative_prompt: Optional[str],
        width: int,
        height: int,
        num_images: int,
        provider_name: str,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate image with a specific provider"""
        try:
            response = await manager.generate_image(
                prompt=prompt,
                negative_prompt=negative_prompt,
                width=width,
                height=height,
                num_images=num_images,
                **kwargs
            )
            
            if response.get("success"):
                logger.info(f"Images generated successfully with {provider_name}")
            
            return response
        
        except Exception as e:
            logger.error(f"Error generating images with {provider_name}: {e}")
            return {
                "success": False,
                "error": "GENERATION_ERROR",
                "message": str(e),
                "images": []
            }

    async def _generate_video_with_provider(
        self,
        manager: MediaManager,
        prompt: str,
        duration: int,
        fps: int,
        width: int,
        height: int,
        provider_name: str,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate video with a specific provider"""
        try:
            response = await manager.generate_video(
                prompt=prompt,
                duration=duration,
                fps=fps,
                width=width,
                height=height,
                **kwargs
            )
            
            if response.get("success"):
                logger.info(f"Video generated successfully with {provider_name}")
            
            return response
        
        except Exception as e:
            logger.error(f"Error generating video with {provider_name}: {e}")
            return {
                "success": False,
                "error": "GENERATION_ERROR",
                "message": str(e),
                "video": None
            }

    # Legacy methods for backward compatibility
    async def generate_image(self, *args, **kwargs):
        """Generate image (backward compatible)"""
        return await self.generate_image_with_fallback(*args, **kwargs)
    
    async def generate_video(self, *args, **kwargs):
        """Generate video (backward compatible)"""
        return await self.generate_video_with_fallback(*args, **kwargs)
    
    def get_provider_info(self) -> Dict[str, Any]:
        """Get information about current media provider and model"""
        if self.manager:
            return self.manager.get_provider_info()
        return {
            "provider": "auto",
            "model": self.model or "auto"
        }
    
    @staticmethod
    def get_available_providers() -> list:
        """Get list of all available media providers"""
        return MediaManager.get_available_providers()
    
    @staticmethod
    def get_providers_for_media_type(media_type: str) -> list:
        """Get providers that support a specific media type (image or video)"""
        return MediaManager.get_providers_for_media_type(media_type)
