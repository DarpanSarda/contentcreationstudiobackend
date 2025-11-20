"""
Generalized Groq Client Manager with comprehensive error handling
"""

from langchain_groq import ChatGroq
from dotenv import load_dotenv
import os
import logging
from typing import Optional, List, Dict, Any
from groq import RateLimitError, APIError, APIConnectionError

load_dotenv()
logger = logging.getLogger(__name__)

# Available Groq models
GROQ_MODELS = {
    "llama-3.3-70b-versatile": "llama-3.3-70b-versatile",
    "llama-3.1-70b-versatile": "llama-3.1-70b-versatile",
    "llama-3.1-8b-instant": "llama-3.1-8b-instant",
    "mixtral-8x7b-32768": "mixtral-8x7b-32768",
    "gemma-7b-it": "gemma-7b-it",
    "gemma2-9b-it": "gemma2-9b-it"
}


class GroqClient:
    """
    Generalized Groq LLM client with error handling and multiple model support.
    """

    def __init__(
        self,
        model: str = "openai/gpt-oss-120b",
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        api_key: Optional[str] = None
    ):
        """
        Initialize Groq client.

        Args:
            model: Model name (default: llama-3.3-70b-versatile)
            temperature: Sampling temperature (0.0 to 2.0)
            max_tokens: Maximum tokens in response
            api_key: Groq API key (defaults to env var GROQ_API_KEY)
        """
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

        if not self.api_key:
            logger.error("GROQ_API_KEY not found in environment variables")
            raise ValueError("GROQ_API_KEY is required")

        try:
            self.client = ChatGroq(
                model=self.model,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                groq_api_key=self.api_key
            )
            logger.info(f"GroqClient initialized with model: {self.model}")

        except Exception as e:
            logger.error(f"Failed to initialize GroqClient: {e}")
            raise

    def invoke(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Invoke the model with a prompt.

        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            **kwargs: Additional parameters (temperature, max_tokens, etc.)

        Returns:
            dict: Response with content and metadata
        """
        if not prompt or not prompt.strip():
            logger.error("Empty prompt provided")
            return {
                "success": False,
                "error": "EMPTY_PROMPT",
                "message": "Prompt cannot be empty",
                "content": None
            }

        try:
            messages = []

            # Add system message if provided
            if system_prompt:
                messages.append(("system", system_prompt))

            # Add user message
            messages.append(("human", prompt))

            logger.info(f"Invoking Groq with model: {self.model}")

            # Invoke the model
            response = self.client.invoke(messages, **kwargs)

            logger.info(f"Successfully received response from Groq")

            return {
                "success": True,
                "content": response.content,
                "model": self.model,
                "usage": {
                    "prompt_tokens": response.response_metadata.get("token_usage", {}).get("prompt_tokens", 0),
                    "completion_tokens": response.response_metadata.get("token_usage", {}).get("completion_tokens", 0),
                    "total_tokens": response.response_metadata.get("token_usage", {}).get("total_tokens", 0)
                },
                "metadata": response.response_metadata
            }

        except RateLimitError as e:
            error_msg = f"Rate limit exceeded: {str(e)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": "RATE_LIMIT",
                "message": "Rate limit exceeded. Please try again later.",
                "content": None
            }

        except APIConnectionError as e:
            error_msg = f"API connection error: {str(e)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": "CONNECTION_ERROR",
                "message": "Failed to connect to Groq API",
                "content": None
            }

        except APIError as e:
            error_msg = f"Groq API error: {str(e)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": "API_ERROR",
                "message": str(e),
                "content": None
            }

        except Exception as e:
            error_msg = f"Unexpected error invoking Groq: {str(e)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": "UNKNOWN_ERROR",
                "message": str(e),
                "content": None
            }

    async def ainvoke(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Async invoke the model with a prompt.

        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            **kwargs: Additional parameters

        Returns:
            dict: Response with content and metadata
        """
        if not prompt or not prompt.strip():
            logger.error("Empty prompt provided")
            return {
                "success": False,
                "error": "EMPTY_PROMPT",
                "message": "Prompt cannot be empty",
                "content": None
            }

        try:
            messages = []

            if system_prompt:
                messages.append(("system", system_prompt))

            messages.append(("human", prompt))

            logger.info(f"Async invoking Groq with model: {self.model}")

            response = await self.client.ainvoke(messages, **kwargs)

            logger.info(f"Successfully received async response from Groq")

            return {
                "success": True,
                "content": response.content,
                "model": self.model,
                "usage": {
                    "prompt_tokens": response.response_metadata.get("token_usage", {}).get("prompt_tokens", 0),
                    "completion_tokens": response.response_metadata.get("token_usage", {}).get("completion_tokens", 0),
                    "total_tokens": response.response_metadata.get("token_usage", {}).get("total_tokens", 0)
                },
                "metadata": response.response_metadata
            }

        except RateLimitError as e:
            error_msg = f"Rate limit exceeded: {str(e)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": "RATE_LIMIT",
                "message": "Rate limit exceeded. Please try again later.",
                "content": None
            }

        except APIConnectionError as e:
            error_msg = f"API connection error: {str(e)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": "CONNECTION_ERROR",
                "message": "Failed to connect to Groq API",
                "content": None
            }

        except APIError as e:
            error_msg = f"Groq API error: {str(e)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": "API_ERROR",
                "message": str(e),
                "content": None
            }

        except Exception as e:
            error_msg = f"Unexpected error in async invoke: {str(e)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": "UNKNOWN_ERROR",
                "message": str(e),
                "content": None
            }

    def stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ):
        """
        Stream response from the model.

        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            **kwargs: Additional parameters

        Yields:
            str: Chunks of response content
        """
        if not prompt or not prompt.strip():
            logger.error("Empty prompt provided for streaming")
            yield {"error": "EMPTY_PROMPT", "message": "Prompt cannot be empty"}
            return

        try:
            messages = []

            if system_prompt:
                messages.append(("system", system_prompt))

            messages.append(("human", prompt))

            logger.info(f"Streaming from Groq with model: {self.model}")

            for chunk in self.client.stream(messages, **kwargs):
                if chunk.content:
                    yield chunk.content

            logger.info("Streaming completed successfully")

        except RateLimitError as e:
            error_msg = f"Rate limit exceeded during streaming: {str(e)}"
            logger.error(error_msg)
            yield {"error": "RATE_LIMIT", "message": "Rate limit exceeded"}

        except Exception as e:
            error_msg = f"Error during streaming: {str(e)}"
            logger.error(error_msg)
            yield {"error": "STREAM_ERROR", "message": str(e)}

    def batch(
        self,
        prompts: List[str],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """
        Process multiple prompts in batch.

        Args:
            prompts: List of prompts
            system_prompt: Optional system prompt for all requests
            **kwargs: Additional parameters

        Returns:
            list: List of responses
        """
        if not prompts:
            logger.error("Empty prompts list provided")
            return [{
                "success": False,
                "error": "EMPTY_PROMPTS",
                "message": "Prompts list cannot be empty",
                "content": None
            }]

        results = []

        try:
            logger.info(f"Processing batch of {len(prompts)} prompts")

            for idx, prompt in enumerate(prompts):
                logger.info(f"Processing prompt {idx + 1}/{len(prompts)}")
                result = self.invoke(prompt, system_prompt, **kwargs)
                results.append(result)

            logger.info(f"Batch processing completed: {len(results)} results")
            return results

        except Exception as e:
            error_msg = f"Error in batch processing: {str(e)}"
            logger.error(error_msg)
            return [{
                "success": False,
                "error": "BATCH_ERROR",
                "message": str(e),
                "content": None
            }]

    def change_model(self, model: str):
        """
        Change the model used by the client.

        Args:
            model: New model name
        """
        if model not in GROQ_MODELS.values():
            logger.warning(f"Model {model} not in known models list")

        try:
            self.model = model
            self.client = ChatGroq(
                model=self.model,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                groq_api_key=self.api_key
            )
            logger.info(f"Model changed to: {model}")

        except Exception as e:
            logger.error(f"Failed to change model: {e}")
            raise

    def get_available_models(self) -> List[str]:
        """
        Get list of available Groq models.

        Returns:
            list: Available model names
        """
        return list(GROQ_MODELS.values())

    def get_model_info(self) -> Dict[str, Any]:
        """
        Get information about the current model configuration.

        Returns:
            dict: Model configuration info
        """
        return {
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "available_models": self.get_available_models()
        }
