"""
LLM Service with Multi-Provider Fallback Support
Automatically falls back to next provider if primary fails
"""

import logging
import json
import os
from typing import Optional, Dict, Any
from LLM.LLMManager import LLMManager
from utils.ProviderPriorityManager import ProviderPriorityManager

logger = logging.getLogger(__name__)


class LLMService:
    """
    LLM Service with multi-provider support and automatic fallback.
    Supports: OpenAI (GPT), Anthropic (Claude), Groq (Llama), DeepSeek, Gemini
    """

    def __init__(
        self,
        provider: str = None,
        model: str = None,
        temperature: float = 0.7,
        user_id: int = None
    ):
        """
        Initialize LLM Service with specified provider.

        Args:
            provider: Provider name (openai, anthropic, groq, deepseek, gemini)
                     If None or 'auto', uses priority-based fallback
            model: Model name (uses provider default if not specified)
            temperature: Sampling temperature (0.0 to 2.0)
            user_id: User ID for priority-based fallback
        """
        self.user_id = user_id
        self.preferred_provider = provider
        self.model = model
        self.temperature = temperature
        self.manager = None
        
        # If specific provider requested, initialize it
        if provider and provider != 'auto':
            try:
                self.manager = LLMManager(
                    provider=provider,
                    model=model,
                    temperature=temperature
                )
                
                provider_info = self.manager.get_provider_info()
                logger.info(
                    f"LLMService initialized with {provider_info['provider']} "
                    f"using model: {provider_info['model']}"
                )
            except Exception as e:
                logger.error(f"Failed to initialize LLMService with {provider}: {e}")
                raise

    async def generate_content_with_fallback(
        self,
        prompt: str,
        system_prompt: Optional[str] = "You are a professional content writer. Generate high-quality, engaging content based on the user's prompt.",
        options: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Generate content with automatic fallback to next provider if primary fails.
        
        Args:
            prompt: User prompt for content generation
            system_prompt: System prompt to guide the model
            options: Optional parameters (max_tokens, temperature, etc.)
        
        Returns:
            dict: Generated content with metadata including which provider was used
        """
        if not prompt or not prompt.strip():
            logger.error("Empty prompt provided to generate_content")
            return {
                "success": False,
                "error": "EMPTY_PROMPT",
                "message": "Prompt cannot be empty",
                "content": None
            }

        # If specific provider requested (not auto), use it without fallback
        if self.preferred_provider and self.preferred_provider != 'auto':
            return await self._generate_with_provider(
                self.manager,
                prompt,
                system_prompt,
                options,
                self.preferred_provider
            )
        
        # Auto mode: Try providers in priority order
        if not self.user_id:
            logger.error("User ID required for auto provider selection")
            return {
                "success": False,
                "error": "NO_USER_ID",
                "message": "User ID required for automatic provider selection",
                "content": None
            }
        
        # Get providers sorted by priority
        providers = ProviderPriorityManager.get_providers_by_priority(
            self.user_id,
            'llm',
            include_keys=True
        )
        
        
        if not providers:
            # No user providers configured - use default Groq from environment
            logger.warning(f"No LLM providers configured for user {self.user_id}, using default Groq")
            import os
            groq_api_key = os.getenv('GROQ_API_KEY')
            
            if not groq_api_key:
                logger.error("No user providers and no GROQ_API_KEY in environment")
                return {
                    "success": False,
                    "error": "NO_PROVIDERS",
                    "message": "No LLM providers configured. Please add API keys in settings or set GROQ_API_KEY in environment.",
                    "content": None
                }
            
            # Use default Groq provider
            providers = [{
                'provider': 'groq',
                'priority': 1,
                'api_key': groq_api_key
            }]
            logger.info("Using default Groq provider from environment")
        
        # Try each provider in priority order
        last_error = None
        for idx, provider_data in enumerate(providers):
            provider_name = provider_data['provider']
            
            try:
                logger.info(f"Trying provider: {provider_name} (priority {provider_data['priority']})")
                
                # Initialize manager for this provider
                manager = LLMManager(
                    provider=provider_name,
                    model=self.model,
                    temperature=self.temperature
                )
                
                # Try to generate
                result = await self._generate_with_provider(
                    manager,
                    prompt,
                    system_prompt,
                    options,
                    provider_name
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
        logger.error(f"All {len(providers)} LLM providers failed. Last error: {last_error}")
        return {
            "success": False,
            "error": "ALL_PROVIDERS_FAILED",
            "message": f"All {len(providers)} configured providers failed. Last error: {last_error}",
            "content": None,
            "providers_tried": [p['provider'] for p in providers],
            "total_providers_tried": len(providers)
        }

    async def _generate_with_provider(
        self,
        manager: LLMManager,
        prompt: str,
        system_prompt: str,
        options: Optional[Dict[str, Any]],
        provider_name: str
    ) -> Dict[str, Any]:
        """Generate content with a specific provider"""
        try:
            kwargs = options or {}
            
            response = await manager.ainvoke(
                prompt=prompt,
                system_prompt=system_prompt,
                **kwargs
            )
            
            if not response.get("success"):
                return response
            
            logger.info(f"Content generated successfully with {provider_name}")
            return response
        
        except Exception as e:
            logger.error(f"Error generating content with {provider_name}: {e}")
            return {
                "success": False,
                "error": "GENERATION_ERROR",
                "message": str(e),
                "content": None
            }

    # Legacy method for backward compatibility
    async def generate_content(
        self,
        prompt: str,
        system_prompt: Optional[str] = "You are a professional content writer. Generate high-quality, engaging content based on the user's prompt.",
        options: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Generate content (backward compatible method).
        Uses fallback if user_id is set, otherwise uses specified provider.
        """
        return await self.generate_content_with_fallback(prompt, system_prompt, options)

    async def improve_content(self, content: str, instructions: str) -> Dict[str, Any]:
        """
        Improve existing content based on instructions.
        Uses fallback mechanism if in auto mode.
        """
        if not content or not content.strip():
            return {
                "success": False,
                "error": "EMPTY_CONTENT",
                "message": "Content cannot be empty",
                "improved_content": None
            }

        if not instructions or not instructions.strip():
            return {
                "success": False,
                "error": "EMPTY_INSTRUCTIONS",
                "message": "Instructions cannot be empty",
                "improved_content": None
            }

        prompt = f"""Improve the following content based on these instructions: {instructions}

Original Content:
{content}

Provide the improved version:"""

        system_prompt = "You are a professional content editor. Improve the content based on the user's instructions while maintaining the core message."

        result = await self.generate_content_with_fallback(prompt, system_prompt)
        
        if result.get("success"):
            return {
                "success": True,
                "improved_content": result.get("content"),
                "original_content": content,
                "instructions": instructions,
                "model": result.get("model"),
                "provider": result.get("provider"),
                "provider_used": result.get("provider_used"),
                "fallback_count": result.get("fallback_count", 0),
                "usage": result.get("usage")
            }
        else:
            return {
                "success": False,
                "error": result.get("error"),
                "message": result.get("message"),
                "improved_content": None
            }
    
    def get_provider_info(self) -> Dict[str, Any]:
        """Get information about current LLM provider and model"""
        if self.manager:
            return self.manager.get_provider_info()
        return {
            "provider": "auto",
            "model": self.model or "auto",
            "temperature": self.temperature
        }
    
    @staticmethod
    def get_available_providers() -> list:
        """Get list of all available LLM providers"""
        return LLMManager.get_available_providers()
