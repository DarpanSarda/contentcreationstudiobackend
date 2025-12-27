"""
LLM Manager - Unified interface for all LLM providers
Manages provider selection and configuration
"""

from typing import Dict, Any, Optional
from LLM.LLMFactory import LLMFactory
from LLM.base.BaseLLMClient import BaseLLMClient
import logging
import os

logger = logging.getLogger(__name__)


class LLMManager:
    """
    Unified LLM manager that handles multiple providers.
    Provides a consistent interface regardless of the underlying provider.
    """
    
    def __init__(
        self,
        provider: str = "groq",
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs
    ):
        """
        Initialize LLM Manager with specified provider.
        
        Args:
            provider: Provider name (openai, anthropic, groq, deepseek, gemini)
            model: Model name (uses provider default if not specified)
            api_key: API key (uses env var if not specified)
            temperature: Sampling temperature (0.0 to 2.0)
            max_tokens: Maximum tokens in response
            **kwargs: Additional provider-specific parameters
        """
        self.provider_name = provider
        self.model_name = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        
        # Create provider client using factory
        try:
            self.client = LLMFactory.create(
                provider=provider,
                model=model,
                api_key=api_key,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs
            )
            logger.info(
                f"LLMManager initialized with provider: {provider}, "
                f"model: {self.client.model}"
            )
        except Exception as e:
            logger.error(f"Failed to initialize LLMManager: {e}")
            raise
    
    async def ainvoke(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate completion asynchronously.
        
        Args:
            prompt: User prompt
            system_prompt: System prompt (optional)
            **kwargs: Additional parameters (temperature, max_tokens, etc.)
        
        Returns:
            dict: {
                "success": bool,
                "content": str,
                "model": str,
                "provider": str,
                "usage": dict,
                "error": str (if success=False),
                "message": str (if success=False)
            }
        """
        return await self.client.ainvoke(prompt, system_prompt, **kwargs)
    
    def invoke(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate completion synchronously.
        
        Same return format as ainvoke()
        """
        return self.client.invoke(prompt, system_prompt, **kwargs)
    
    def get_provider_info(self) -> Dict[str, Any]:
        """Get information about current provider and model"""
        return {
            "provider": self.provider_name,
            "model": self.client.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens
        }
    
    def get_available_models(self) -> list:
        """Get list of available models for current provider"""
        return self.client.get_available_models()
    
    def validate_api_key(self) -> bool:
        """Validate that the API key is working"""
        return self.client.validate_api_key()
    
    @staticmethod
    def get_available_providers() -> list:
        """Get list of all available providers"""
        return LLMFactory.get_available_providers()
    
    @staticmethod
    def get_provider_default_model(provider: str) -> Optional[str]:
        """Get default model for a specific provider"""
        return LLMFactory.get_default_model(provider)
