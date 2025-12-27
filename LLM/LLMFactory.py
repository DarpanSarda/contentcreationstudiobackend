"""
LLM Provider Factory - Creates appropriate LLM client based on provider name
"""

from typing import Optional
from LLM.base.BaseLLMClient import BaseLLMClient
from LLM.providers.OpenAIClient import OpenAIClient
from LLM.providers.AnthropicClient import AnthropicClient
from LLM.providers.DeepSeekClient import DeepSeekClient
from LLM.providers.GeminiClient import GeminiClient
from LLM.GroqClient import GroqClient  # Existing Groq client
import logging
import os

logger = logging.getLogger(__name__)


class LLMFactory:
    """
    Factory for creating LLM provider instances.
    Supports: OpenAI, Anthropic, Groq, DeepSeek, Qwen, Gemini
    """
    
    # Provider registry
    PROVIDERS = {
        "openai": OpenAIClient,
        "anthropic": AnthropicClient,
        "groq": GroqClient,
        "deepseek": DeepSeekClient,
        "gemini": GeminiClient
    }
    
    # Default models for each provider
    DEFAULT_MODELS = {
        "openai": "gpt-4o-mini",
        "anthropic": "claude-3-5-sonnet-20241022",
        "groq": "openai/gpt-oss-120b",
        "deepseek": "deepseek-chat",
        "gemini": "gemini-2.0-flash-exp"
    }
    
    # Environment variable names for API keys
    API_KEY_ENV_VARS = {
        "openai": "OPENAI_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY",
        "groq": "GROQ_API_KEY",
        "deepseek": "DEEPSEEK_API_KEY",
        "gemini": "GOOGLE_API_KEY"
    }
    
    @classmethod
    def create(
        cls,
        provider: str,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs
    ) -> BaseLLMClient:
        """
        Create LLM client for specified provider.
        
        Args:
            provider: Provider name (openai, anthropic, groq, deepseek, gemini)
            model: Model name (uses default if not specified)
            api_key: API key (uses env var if not specified)
            temperature: Sampling temperature
            max_tokens: Maximum tokens in response
            **kwargs: Additional provider-specific parameters
        
        Returns:
            BaseLLMClient: Initialized LLM client
        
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
        
        logger.info(f"Creating {provider} client with model: {model}")
        
        return provider_class(
            model=model,
            api_key=api_key,
            temperature=temperature,
            max_tokens=max_tokens,
            **kwargs
        )
    
    @classmethod
    def get_available_providers(cls) -> list:
        """Return list of available providers"""
        return list(cls.PROVIDERS.keys())
    
    @classmethod
    def get_default_model(cls, provider: str) -> Optional[str]:
        """Get default model for a provider"""
        return cls.DEFAULT_MODELS.get(provider.lower())
    
    @classmethod
    def get_api_key_env_var(cls, provider: str) -> Optional[str]:
        """Get environment variable name for provider's API key"""
        return cls.API_KEY_ENV_VARS.get(provider.lower())
