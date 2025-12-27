"""
Base Media Generator - Abstract interface for image and video generation providers
All media generation providers must inherit from this class
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class MediaType(Enum):
    """Media generation types"""
    IMAGE = "image"
    VIDEO = "video"


class BaseMediaGenerator(ABC):
    """
    Abstract base class for all media generation providers.
    Supports both image and video generation.
    """
    
    def __init__(
        self,
        api_key: str,
        model: Optional[str] = None,
        **kwargs
    ):
        """
        Initialize media generator.
        
        Args:
            api_key: API key for the provider
            model: Model identifier (optional)
            **kwargs: Additional provider-specific parameters
        """
        self.api_key = api_key
        self.model = model
        self.provider_name = self._get_provider_name()
        self.supported_media_types = self._get_supported_media_types()
        
        logger.info(f"Initializing {self.provider_name} media generator")
    
    @abstractmethod
    def _get_provider_name(self) -> str:
        """Return the provider name (e.g., 'OpenAI', 'Stability AI')"""
        pass
    
    @abstractmethod
    def _get_supported_media_types(self) -> List[MediaType]:
        """Return list of supported media types (IMAGE, VIDEO)"""
        pass
    
    @abstractmethod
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
        Generate images from prompt.
        
        Args:
            prompt: Text description of desired image
            negative_prompt: What to avoid in the image
            width: Image width in pixels
            height: Image height in pixels
            num_images: Number of images to generate
            **kwargs: Provider-specific parameters
        
        Returns:
            dict: {
                "success": bool,
                "images": [
                    {
                        "url": str,
                        "path": str,
                        "prompt": str,
                        "model": str
                    }
                ],
                "provider": str,
                "error": str (if success=False),
                "message": str (if success=False)
            }
        """
        pass
    
    @abstractmethod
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
        Generate video from prompt.
        
        Args:
            prompt: Text description of desired video
            duration: Video duration in seconds
            fps: Frames per second
            width: Video width in pixels
            height: Video height in pixels
            **kwargs: Provider-specific parameters
        
        Returns:
            dict: {
                "success": bool,
                "video": {
                    "url": str,
                    "path": str,
                    "prompt": str,
                    "duration": int,
                    "model": str
                },
                "provider": str,
                "error": str (if success=False),
                "message": str (if success=False)
            }
        """
        pass
    
    def supports_media_type(self, media_type: MediaType) -> bool:
        """Check if provider supports given media type"""
        return media_type in self.supported_media_types
    
    def _format_error_response(
        self,
        error: Exception,
        error_type: str = "GENERATION_ERROR"
    ) -> Dict[str, Any]:
        """Format error response consistently"""
        return {
            "success": False,
            "provider": self.provider_name,
            "error": error_type,
            "message": str(error)
        }
    
    def _format_image_success_response(
        self,
        images: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Format successful image generation response"""
        return {
            "success": True,
            "images": images,
            "provider": self.provider_name,
            "error": None,
            "message": None
        }
    
    def _format_video_success_response(
        self,
        video: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Format successful video generation response"""
        return {
            "success": True,
            "video": video,
            "provider": self.provider_name,
            "error": None,
            "message": None
        }
