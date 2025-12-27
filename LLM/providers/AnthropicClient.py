"""
Anthropic LLM Client - Claude 3.5 Sonnet, Claude 3 Opus, Claude 3 Haiku
"""

from LLM.base.BaseLLMClient import BaseLLMClient
from typing import Dict, Any, Optional, List
import logging
import asyncio
from anthropic import AsyncAnthropic, Anthropic
from anthropic import RateLimitError, APIError, APIConnectionError, AuthenticationError

logger = logging.getLogger(__name__)


class AnthropicClient(BaseLLMClient):
    """Anthropic LLM client supporting Claude models"""
    
    # Available Anthropic models
    MODELS = {
        "claude-3-5-sonnet-20241022": "claude-3-5-sonnet-20241022",
        "claude-3-5-sonnet-20240620": "claude-3-5-sonnet-20240620",
        "claude-3-opus-20240229": "claude-3-opus-20240229",
        "claude-3-sonnet-20240229": "claude-3-sonnet-20240229",
        "claude-3-haiku-20240307": "claude-3-haiku-20240307"
    }
    
    def __init__(
        self,
        model: str = "claude-3-5-sonnet-20241022",
        api_key: str = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = 4096,
        **kwargs
    ):
        super().__init__(model, api_key, temperature, max_tokens, **kwargs)
        
        if not self.api_key:
            raise ValueError("Anthropic API key is required")
        
        self.async_client = AsyncAnthropic(api_key=self.api_key)
        self.sync_client = Anthropic(api_key=self.api_key)
    
    def _get_provider_name(self) -> str:
        return "Anthropic"
    
    async def ainvoke(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate completion using Anthropic API (async)"""
        try:
            # Merge kwargs with instance defaults
            temperature = kwargs.get("temperature", self.temperature)
            max_tokens = kwargs.get("max_tokens", self.max_tokens or 4096)
            
            # Build request parameters
            request_params = {
                "model": self.model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": [{"role": "user", "content": prompt}]
            }
            
            if system_prompt:
                request_params["system"] = system_prompt
            
            response = await self.async_client.messages.create(**request_params)
            
            content = response.content[0].text
            usage = {
                "prompt_tokens": response.usage.input_tokens,
                "completion_tokens": response.usage.output_tokens,
                "total_tokens": response.usage.input_tokens + response.usage.output_tokens
            }
            
            return self._format_success_response(content, usage)
        
        except RateLimitError as e:
            logger.error(f"Anthropic rate limit error: {e}")
            return self._format_error_response(e, "RATE_LIMIT_ERROR")
        
        except AuthenticationError as e:
            logger.error(f"Anthropic authentication error: {e}")
            return self._format_error_response(e, "AUTHENTICATION_ERROR")
        
        except APIConnectionError as e:
            logger.error(f"Anthropic connection error: {e}")
            return self._format_error_response(e, "CONNECTION_ERROR")
        
        except APIError as e:
            logger.error(f"Anthropic API error: {e}")
            return self._format_error_response(e, "API_ERROR")
        
        except Exception as e:
            logger.error(f"Anthropic unexpected error: {e}")
            return self._format_error_response(e, "UNKNOWN_ERROR")
    
    def invoke(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate completion using Anthropic API (sync)"""
        try:
            temperature = kwargs.get("temperature", self.temperature)
            max_tokens = kwargs.get("max_tokens", self.max_tokens or 4096)
            
            request_params = {
                "model": self.model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": [{"role": "user", "content": prompt}]
            }
            
            if system_prompt:
                request_params["system"] = system_prompt
            
            response = self.sync_client.messages.create(**request_params)
            
            content = response.content[0].text
            usage = {
                "prompt_tokens": response.usage.input_tokens,
                "completion_tokens": response.usage.output_tokens,
                "total_tokens": response.usage.input_tokens + response.usage.output_tokens
            }
            
            return self._format_success_response(content, usage)
        
        except Exception as e:
            logger.error(f"Anthropic sync error: {e}")
            return self._format_error_response(e, "UNKNOWN_ERROR")
    
    def get_available_models(self) -> List[str]:
        """Return list of available Anthropic models"""
        return list(self.MODELS.keys())
    
    def validate_api_key(self) -> bool:
        """Validate Anthropic API key"""
        try:
            # Try a minimal request to validate
            self.sync_client.messages.create(
                model=self.model,
                max_tokens=10,
                messages=[{"role": "user", "content": "test"}]
            )
            return True
        except Exception as e:
            logger.error(f"Anthropic API key validation failed: {e}")
            return False
