"""
OpenAI LLM Client - GPT-4, GPT-3.5-turbo, GPT-4o
"""

from LLM.base.BaseLLMClient import BaseLLMClient
from typing import Dict, Any, Optional, List
import logging
import asyncio
from openai import AsyncOpenAI, OpenAI
from openai import RateLimitError, APIError, APIConnectionError, AuthenticationError

logger = logging.getLogger(__name__)


class OpenAIClient(BaseLLMClient):
    """OpenAI LLM client supporting GPT models"""
    
    # Available OpenAI models
    MODELS = {
        "gpt-4o": "gpt-4o",
        "gpt-4o-mini": "gpt-4o-mini",
        "gpt-4-turbo": "gpt-4-turbo",
        "gpt-4": "gpt-4",
        "gpt-3.5-turbo": "gpt-3.5-turbo",
        "gpt-3.5-turbo-16k": "gpt-3.5-turbo-16k"
    }
    
    def __init__(
        self,
        model: str = "gpt-4o-mini",
        api_key: str = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs
    ):
        super().__init__(model, api_key, temperature, max_tokens, **kwargs)
        
        if not self.api_key:
            raise ValueError("OpenAI API key is required")
        
        self.async_client = AsyncOpenAI(api_key=self.api_key)
        self.sync_client = OpenAI(api_key=self.api_key)
    
    def _get_provider_name(self) -> str:
        return "OpenAI"
    
    async def ainvoke(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate completion using OpenAI API (async)"""
        try:
            messages = []
            
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            
            messages.append({"role": "user", "content": prompt})
            
            # Merge kwargs with instance defaults
            temperature = kwargs.get("temperature", self.temperature)
            max_tokens = kwargs.get("max_tokens", self.max_tokens)
            
            response = await self.async_client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens
            )
            
            content = response.choices[0].message.content
            usage = {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens
            }
            
            return self._format_success_response(content, usage)
        
        except RateLimitError as e:
            logger.error(f"OpenAI rate limit error: {e}")
            return self._format_error_response(e, "RATE_LIMIT_ERROR")
        
        except AuthenticationError as e:
            logger.error(f"OpenAI authentication error: {e}")
            return self._format_error_response(e, "AUTHENTICATION_ERROR")
        
        except APIConnectionError as e:
            logger.error(f"OpenAI connection error: {e}")
            return self._format_error_response(e, "CONNECTION_ERROR")
        
        except APIError as e:
            logger.error(f"OpenAI API error: {e}")
            return self._format_error_response(e, "API_ERROR")
        
        except Exception as e:
            logger.error(f"OpenAI unexpected error: {e}")
            return self._format_error_response(e, "UNKNOWN_ERROR")
    
    def invoke(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate completion using OpenAI API (sync)"""
        try:
            messages = []
            
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            
            messages.append({"role": "user", "content": prompt})
            
            temperature = kwargs.get("temperature", self.temperature)
            max_tokens = kwargs.get("max_tokens", self.max_tokens)
            
            response = self.sync_client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens
            )
            
            content = response.choices[0].message.content
            usage = {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens
            }
            
            return self._format_success_response(content, usage)
        
        except Exception as e:
            logger.error(f"OpenAI sync error: {e}")
            return self._format_error_response(e, "UNKNOWN_ERROR")
    
    def get_available_models(self) -> List[str]:
        """Return list of available OpenAI models"""
        return list(self.MODELS.keys())
    
    def validate_api_key(self) -> bool:
        """Validate OpenAI API key"""
        try:
            self.sync_client.models.list()
            return True
        except Exception as e:
            logger.error(f"OpenAI API key validation failed: {e}")
            return False
