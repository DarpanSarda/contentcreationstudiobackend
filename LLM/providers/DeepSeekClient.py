"""
DeepSeek LLM Client - DeepSeek-V2, DeepSeek-Coder
"""

from LLM.base.BaseLLMClient import BaseLLMClient
from typing import Dict, Any, Optional, List
import logging
import asyncio
from openai import AsyncOpenAI, OpenAI  # DeepSeek uses OpenAI-compatible API

logger = logging.getLogger(__name__)


class DeepSeekClient(BaseLLMClient):
    """DeepSeek LLM client using OpenAI-compatible API"""
    
    # Available DeepSeek models
    MODELS = {
        "deepseek-chat": "deepseek-chat",
        "deepseek-coder": "deepseek-coder"
    }
    
    BASE_URL = "https://api.deepseek.com"
    
    def __init__(
        self,
        model: str = "deepseek-chat",
        api_key: str = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs
    ):
        super().__init__(model, api_key, temperature, max_tokens, **kwargs)
        
        if not self.api_key:
            raise ValueError("DeepSeek API key is required")
        
        self.async_client = AsyncOpenAI(
            api_key=self.api_key,
            base_url=self.BASE_URL
        )
        self.sync_client = OpenAI(
            api_key=self.api_key,
            base_url=self.BASE_URL
        )
    
    def _get_provider_name(self) -> str:
        return "DeepSeek"
    
    async def ainvoke(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate completion using DeepSeek API (async)"""
        try:
            messages = []
            
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            
            messages.append({"role": "user", "content": prompt})
            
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
        
        except Exception as e:
            logger.error(f"DeepSeek error: {e}")
            error_type = "RATE_LIMIT_ERROR" if "rate" in str(e).lower() else "API_ERROR"
            return self._format_error_response(e, error_type)
    
    def invoke(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate completion using DeepSeek API (sync)"""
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
            logger.error(f"DeepSeek sync error: {e}")
            return self._format_error_response(e, "API_ERROR")
    
    def get_available_models(self) -> List[str]:
        """Return list of available DeepSeek models"""
        return list(self.MODELS.keys())
    
    def validate_api_key(self) -> bool:
        """Validate DeepSeek API key"""
        try:
            self.sync_client.models.list()
            return True
        except Exception as e:
            logger.error(f"DeepSeek API key validation failed: {e}")
            return False
