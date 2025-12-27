from typing import Optional
from media.base.BaseMediaGenerator import BaseMediaGenerator, MediaType
from media.providers.OpenAIImageGenerator import OpenAIImageGenerator
from media.providers.StabilityAIGenerator import StabilityAIGenerator
from media.providers.GoogleImagenGenerator import GoogleImagenGenerator
from media.providers.ReplicateGenerator import ReplicateGenerator
import logging
import os

logger = logging.getLogger(__name__)


class MediaFactory:
    """
    Factory for creating media generation provider instances.
    Supports: OpenAI DALL-E, Stability AI, Google Imagen, Replicate
    """
    
    # Provider registry
    PROVIDERS = {
        "openai": OpenAIImageGenerator,
        "stability": StabilityAIGenerator,
        "google": GoogleImagenGenerator,
        "replicate": ReplicateGenerator
    }
    
    # Default models for each provider
    DEFAULT_MODELS = {
        "openai": "dall-e-3",
        "stability": "sd3-large-turbo",
        "google": "gemini-2.5-flash-image",
        "replicate": "flux-schnell"
    }
    
    # Environment variable names for API keys
    API_KEY_ENV_VARS = {
        "openai": "OPENAI_API_KEY",
        "stability": "STABILITY_API_KEY",
        "google": "GOOGLE_API_KEY",
        "replicate": "REPLICATE_API_TOKEN"
    }
    
    # Supported media types per provider
    PROVIDER_MEDIA_TYPES = {
        "openai": [MediaType.IMAGE],
        "stability": [MediaType.IMAGE, MediaType.VIDEO],
        "google": [MediaType.IMAGE],
        "replicate": [MediaType.IMAGE, MediaType.VIDEO]
    }
    
    @classmethod
    def create(
        cls,
        provider: str,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        **kwargs
    ) -> BaseMediaGenerator:
        """
        Create media generator for specified provider.
        
        Args:
            provider: Provider name (openai, stability, google, replicate, runway)
            model: Model name (uses default if not specified)
            api_key: API key (uses env var if not specified)
            **kwargs: Additional provider-specific parameters
        
        Returns:
            BaseMediaGenerator: Initialized media generator
        
        Raises:
            ValueError: If provider is not supported or API key is missing
        """
        provider = provider.lower()
        
        if provider not in cls.PROVIDERS:
            raise ValueError(
                f"Unsupported provider: {provider}. "
                f"Supported providers: {', '.join(cls.PROVIDERS.keys())}"
            )
        
        # Get API key from parameter or environment
        if not api_key:
            env_var = cls.API_KEY_ENV_VARS.get(provider)
            api_key = os.getenv(env_var)
            
            if not api_key:
                raise ValueError(
                    f"API key required for {provider}. "
                    f"Provide api_key parameter or set {env_var} environment variable."
                )
        
        # Use default model if not specified
        if not model:
            model = cls.DEFAULT_MODELS.get(provider)
        
        # Get provider class and instantiate
        provider_class = cls.PROVIDERS[provider]
        
        logger.info(f"Creating {provider} media generator with model: {model}")
        
        return provider_class(
            api_key=api_key,
            model=model,
            **kwargs
        )
    
    @classmethod
    def get_available_providers(cls) -> list:
        """Return list of available providers"""
        return list(cls.PROVIDERS.keys())
    
    @classmethod
    def get_providers_for_media_type(cls, media_type: MediaType) -> list:
        """Get providers that support a specific media type"""
        return [
            provider for provider, types in cls.PROVIDER_MEDIA_TYPES.items()
            if media_type in types
        ]
    
    @classmethod
    def get_default_model(cls, provider: str) -> Optional[str]:
        """Get default model for a provider"""
        return cls.DEFAULT_MODELS.get(provider.lower())
    
    @classmethod
    def get_api_key_env_var(cls, provider: str) -> Optional[str]:
        """Get environment variable name for provider's API key"""
        return cls.API_KEY_ENV_VARS.get(provider.lower())
