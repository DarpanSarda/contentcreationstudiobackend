"""
Base LLM Client - Abstract interface for all LLM providers
All provider implementations must inherit from this class
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
import logging

logger = logging.getLogger(__name__)


class BaseLLMClient(ABC):
    """
    Abstract base class for all LLM providers.
    Ensures consistent interface across OpenAI, Anthropic, Groq, DeepSeek, Qwen, Gemini, etc.
    """
    
    def __init__(
        self,
        model: str,
        api_key: str,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs
    ):
        """
        Initialize LLM client.
        
        Args:
            model: Model identifier (e.g., "gpt-4", "claude-3-5-sonnet")
            api_key: API key for the provider
            temperature: Sampling temperature (0.0 to 2.0)
            max_tokens: Maximum tokens in response
            **kwargs: Additional provider-specific parameters
        """
        self.model = model
        self.api_key = api_key
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.provider_name = self._get_provider_name()
        
        logger.info(f"Initializing {self.provider_name} with model: {model}")
    
    @abstractmethod
    def _get_provider_name(self) -> str:
        """Return the provider name (e.g., 'OpenAI', 'Anthropic')"""
        pass
    
    @abstractmethod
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
                "usage": {
                    "prompt_tokens": int,
                    "completion_tokens": int,
                    "total_tokens": int
                },
                "error": str (if success=False),
                "message": str (if success=False)
            }
        """
        pass
    
    @abstractmethod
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
        pass
    
    @abstractmethod
    def get_available_models(self) -> List[str]:
        """Return list of available models for this provider"""
        pass
    
    @abstractmethod
    def validate_api_key(self) -> bool:
        """Validate that the API key is working"""
        pass
    
    def _format_error_response(
        self,
        error: Exception,
        error_type: str = "UNKNOWN_ERROR"
    ) -> Dict[str, Any]:
        """
        Format error response consistently across all providers.
        
        Args:
            error: Exception that occurred
            error_type: Type of error (RATE_LIMIT, API_ERROR, etc.)
        
        Returns:
            dict: Standardized error response
        """
        return {
            "success": False,
            "content": None,
            "model": self.model,
            "provider": self.provider_name,
            "error": error_type,
            "message": str(error),
            "usage": None
        }
    
    def _format_success_response(
        self,
        content: str,
        usage: Optional[Dict[str, int]] = None
    ) -> Dict[str, Any]:
        """
        Format success response consistently across all providers.
        
        Args:
            content: Generated content
            usage: Token usage statistics
        
        Returns:
            dict: Standardized success response
        """
        return {
            "success": True,
            "content": content,
            "model": self.model,
            "provider": self.provider_name,
            "usage": usage or {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0
            },
            "error": None,
            "message": None
        }
