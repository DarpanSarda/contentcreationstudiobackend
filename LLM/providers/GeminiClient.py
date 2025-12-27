"""
Google Gemini LLM Client - Gemini Pro, Gemini Flash
"""

from LLM.base.BaseLLMClient import BaseLLMClient
from typing import Dict, Any, Optional, List
import logging
import google.generativeai as genai

logger = logging.getLogger(__name__)


class GeminiClient(BaseLLMClient):
    """Google Gemini LLM client"""
    
    # Available Gemini models
    MODELS = {
        "gemini-2.0-flash-exp": "gemini-2.0-flash-exp",
        "gemini-1.5-pro": "gemini-1.5-pro",
        "gemini-1.5-flash": "gemini-1.5-flash",
        "gemini-1.5-flash-8b": "gemini-1.5-flash-8b"
    }
    
    def __init__(
        self,
        model: str = "gemini-2.0-flash-exp",
        api_key: str = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs
    ):
        super().__init__(model, api_key, temperature, max_tokens, **kwargs)
        
        if not self.api_key:
            raise ValueError("Google API key is required")
        
        genai.configure(api_key=self.api_key)
        self.client = genai.GenerativeModel(self.model)
    
    def _get_provider_name(self) -> str:
        return "Google Gemini"
    
    async def ainvoke(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate completion using Gemini API (async)"""
        try:
            # Combine system prompt and user prompt
            full_prompt = prompt
            if system_prompt:
                full_prompt = f"{system_prompt}\n\n{prompt}"
            
            temperature = kwargs.get("temperature", self.temperature)
            max_tokens = kwargs.get("max_tokens", self.max_tokens)
            
            generation_config = {
                "temperature": temperature,
            }
            if max_tokens:
                generation_config["max_output_tokens"] = max_tokens
            
            response = await self.client.generate_content_async(
                full_prompt,
                generation_config=generation_config
            )
            
            content = response.text
            
            # Gemini doesn't provide detailed token usage in the same way
            usage = {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0
            }
            
            return self._format_success_response(content, usage)
        
        except Exception as e:
            logger.error(f"Gemini error: {e}")
            error_type = "RATE_LIMIT_ERROR" if "quota" in str(e).lower() else "API_ERROR"
            return self._format_error_response(e, error_type)
    
    def invoke(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate completion using Gemini API (sync)"""
        try:
            full_prompt = prompt
            if system_prompt:
                full_prompt = f"{system_prompt}\n\n{prompt}"
            
            temperature = kwargs.get("temperature", self.temperature)
            max_tokens = kwargs.get("max_tokens", self.max_tokens)
            
            generation_config = {
                "temperature": temperature,
            }
            if max_tokens:
                generation_config["max_output_tokens"] = max_tokens
            
            response = self.client.generate_content(
                full_prompt,
                generation_config=generation_config
            )
            
            content = response.text
            usage = {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0
            }
            
            return self._format_success_response(content, usage)
        
        except Exception as e:
            logger.error(f"Gemini sync error: {e}")
            return self._format_error_response(e, "API_ERROR")
    
    def get_available_models(self) -> List[str]:
        """Return list of available Gemini models"""
        return list(self.MODELS.keys())
    
    def validate_api_key(self) -> bool:
        """Validate Google API key"""
        try:
            # Try a minimal generation to validate
            self.client.generate_content("test")
            return True
        except Exception as e:
            logger.error(f"Gemini API key validation failed: {e}")
            return False
