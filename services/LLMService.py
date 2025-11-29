"""
LLM Service for content generation and improvement
"""

import logging
import json
from typing import Optional, Dict, Any
from LLM.GroqClient import GroqClient

logger = logging.getLogger(__name__)


class LLMService:

    def __init__(self, model: str = "openai/gpt-oss-120b", temperature: float = 0.7):
        """
        Initialize LLM Service with GroqClient.

        Args:
            model: Model name for Groq client
            temperature: Sampling temperature (0.0 to 2.0)
        """
        try:
            self.client = GroqClient(model=model, temperature=temperature)
            logger.info(f"LLMService initialized with model: {model}")
        except Exception as e:
            logger.error(f"Failed to initialize LLMService: {e}")
            raise

    async def generate_content(self, prompt: str,system_prompt: Optional[str] = "You are a professional content writer. Generate high-quality, engaging content based on the user's prompt.", options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Generate content from a prompt.

        Args:
            prompt: User prompt for content generation
            options: Optional parameters (max_tokens, temperature, etc.)

        Returns:
            dict: Generated content with metadata
        """
        if not prompt or not prompt.strip():
            logger.error("Empty prompt provided to generate_content")
            return {
                "success": False,
                "error": "EMPTY_PROMPT",
                "message": "Prompt cannot be empty",
                "content": None
            }

        try:
            logger.info(f"Generating content with prompt: {prompt[:100]}...")

            # Merge options with kwargs
            kwargs = options or {}

            response = await self.client.ainvoke(
                prompt=prompt,
                system_prompt=system_prompt,
                **kwargs
            )

            if not response.get("success"):
                return response

            logger.info("Content generated successfully")
            return {
                "success": True,
                "content": response.get("content"),
                "model": response.get("model"),
                "usage": response.get("usage")
            }

        except Exception as e:
            logger.error(f"Error generating content: {e}")
            return {
                "success": False,
                "error": "GENERATION_ERROR",
                "message": str(e),
                "content": None
            }

    async def improve_content(self, content: str, instructions: str) -> Dict[str, Any]:
        """
        Improve existing content based on instructions.

        Args:
            content: Original content to improve
            instructions: Instructions for improvement

        Returns:
            dict: Improved content with metadata
        """
        if not content or not content.strip():
            logger.error("Empty content provided to improve_content")
            return {
                "success": False,
                "error": "EMPTY_CONTENT",
                "message": "Content cannot be empty",
                "improved_content": None
            }

        if not instructions or not instructions.strip():
            logger.error("Empty instructions provided to improve_content")
            return {
                "success": False,
                "error": "EMPTY_INSTRUCTIONS",
                "message": "Instructions cannot be empty",
                "improved_content": None
            }

        try:
            logger.info(f"Improving content with instructions: {instructions[:100]}...")

            prompt = f"""Improve the following content based on these instructions: {instructions}

Original Content:
{content}

Provide the improved version:"""

            system_prompt = "You are a professional content editor. Improve the content based on the user's instructions while maintaining the core message."

            response = await self.client.ainvoke(
                prompt=prompt,
                system_prompt=system_prompt
            )

            if not response.get("success"):
                return {
                    "success": False,
                    "error": response.get("error"),
                    "message": response.get("message"),
                    "improved_content": None
                }

            logger.info("Content improved successfully")
            return {
                "success": True,
                "improved_content": response.get("content"),
                "original_content": content,
                "instructions": instructions,
                "model": response.get("model"),
                "usage": response.get("usage")
            }

        except Exception as e:
            logger.error(f"Error improving content: {e}")
            return {
                "success": False,
                "error": "IMPROVEMENT_ERROR",
                "message": str(e),
                "improved_content": None
            }

    async def check_grammar(self, text: str) -> Dict[str, Any]:
        """
        Check grammar and return corrections.

        Args:
            text: Text to check for grammar errors

        Returns:
            dict: Grammar errors and suggestions
        """
        if not text or not text.strip():
            logger.error("Empty text provided to check_grammar")
            return {
                "success": False,
                "error": "EMPTY_TEXT",
                "message": "Text cannot be empty",
                "errors": [],
                "suggestions": []
            }

        try:
            logger.info(f"Checking grammar for text: {text[:100]}...")

            prompt = f"""Check the following text for grammar errors and provide corrections.

Text:
{text}

Provide a JSON response with the following structure:
{{
    "has_errors": true/false,
    "errors": [
        {{
            "error": "description of error",
            "location": "the problematic text",
            "suggestion": "corrected version"
        }}
    ],
    "corrected_text": "fully corrected version of the text"
}}"""

            system_prompt = "You are a professional grammar checker. Identify and correct grammar errors. Always respond with valid JSON."

            response = await self.client.ainvoke(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=0.3  # Lower temperature for more consistent output
            )

            if not response.get("success"):
                return {
                    "success": False,
                    "error": response.get("error"),
                    "message": response.get("message"),
                    "errors": [],
                    "suggestions": []
                }

            # Parse JSON response
            try:
                content = response.get("content", "")
                # Try to extract JSON from markdown code blocks if present
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0].strip()

                result = json.loads(content)

                logger.info("Grammar check completed successfully")
                return {
                    "success": True,
                    "grammar_check": {
                        "has_errors": result.get("has_errors", False),
                        "errors": result.get("errors", []),
                        "corrected_text": result.get("corrected_text", text)
                    },
                    "original_text": text,
                    "model": response.get("model"),
                    "usage": response.get("usage")
                }

            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse grammar check response: {e}")
                return {
                    "success": False,
                    "error": "PARSE_ERROR",
                    "message": f"Failed to parse response: {str(e)}",
                    "raw_response": response.get("content"),
                    "errors": [],
                    "suggestions": []
                }

        except Exception as e:
            logger.error(f"Error checking grammar: {e}")
            return {
                "success": False,
                "error": "GRAMMAR_CHECK_ERROR",
                "message": str(e),
                "errors": [],
                "suggestions": []
            }

    async def analyze_tone(self, text: str) -> Dict[str, Any]:
        """
        Analyze the tone of the text.

        Args:
            text: Text to analyze

        Returns:
            dict: Tone analysis (professional/casual/friendly/etc)
        """
        if not text or not text.strip():
            logger.error("Empty text provided to analyze_tone")
            return {
                "success": False,
                "error": "EMPTY_TEXT",
                "message": "Text cannot be empty",
                "tone": None
            }

        try:
            logger.info(f"Analyzing tone for text: {text[:100]}...")

            prompt = f"""Analyze the tone of the following text and provide a detailed analysis.

Text:
{text}

Provide a JSON response with the following structure:
{{
    "primary_tone": "the main tone (e.g., professional, casual, friendly, formal, enthusiastic, etc.)",
    "tone_score": 0-100 (confidence score),
    "secondary_tones": ["list", "of", "secondary", "tones"],
    "analysis": "brief explanation of the tone",
    "suggestions": "suggestions for tone improvement if needed"
}}"""

            system_prompt = "You are a professional content analyst specializing in tone analysis. Always respond with valid JSON."

            response = await self.client.ainvoke(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=0.5
            )

            if not response.get("success"):
                return {
                    "success": False,
                    "error": response.get("error"),
                    "message": response.get("message"),
                    "tone": None
                }

            # Parse JSON response
            try:
                content = response.get("content", "")
                # Try to extract JSON from markdown code blocks if present
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0].strip()

                result = json.loads(content)

                logger.info("Tone analysis completed successfully")
                return {
                    "success": True,
                    "tone_analysis": {
                        "primary_tone": result.get("primary_tone"),
                        "tone_score": result.get("tone_score"),
                        "secondary_tones": result.get("secondary_tones", []),
                        "analysis": result.get("analysis"),
                        "suggestions": result.get("suggestions")
                    },
                    "original_text": text,
                    "model": response.get("model"),
                    "usage": response.get("usage")
                }

            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse tone analysis response: {e}")
                return {
                    "success": False,
                    "error": "PARSE_ERROR",
                    "message": f"Failed to parse response: {str(e)}",
                    "raw_response": response.get("content"),
                    "tone": None
                }

        except Exception as e:
            logger.error(f"Error analyzing tone: {e}")
            return {
                "success": False,
                "error": "TONE_ANALYSIS_ERROR",
                "message": str(e),
                "tone": None
            }

    async def generate_title(self, content: str, count: int = 5) -> Dict[str, Any]:
        """
        Generate catchy titles for content.

        Args:
            content: Content to generate titles for
            count: Number of titles to generate (default: 5)

        Returns:
            dict: List of generated titles
        """
        if not content or not content.strip():
            logger.error("Empty content provided to generate_title")
            return {
                "success": False,
                "error": "EMPTY_CONTENT",
                "message": "Content cannot be empty",
                "titles": []
            }

        try:
            logger.info(f"Generating {count} titles for content: {content[:100]}...")

            prompt = f"""Generate {count} catchy, engaging titles for the following content.

Content:
{content}

Provide a JSON response with the following structure:
{{
    "titles": [
        "Title 1",
        "Title 2",
        "Title 3",
        ...
    ]
}}"""

            system_prompt = f"You are a professional content writer specializing in creating catchy titles. Generate exactly {count} diverse, engaging titles. Always respond with valid JSON."

            response = await self.client.ainvoke(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=0.8  # Higher temperature for creativity
            )

            if not response.get("success"):
                return {
                    "success": False,
                    "error": response.get("error"),
                    "message": response.get("message"),
                    "titles": []
                }

            # Parse JSON response
            try:
                content_response = response.get("content", "")
                # Try to extract JSON from markdown code blocks if present
                if "```json" in content_response:
                    content_response = content_response.split("```json")[1].split("```")[0].strip()
                elif "```" in content_response:
                    content_response = content_response.split("```")[1].split("```")[0].strip()

                result = json.loads(content_response)

                titles = result.get("titles", [])

                logger.info(f"Generated {len(titles)} titles successfully")
                return {
                    "success": True,
                    "titles": titles,
                    "count": len(titles),
                    "model": response.get("model"),
                    "usage": response.get("usage")
                }

            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse title generation response: {e}")
                return {
                    "success": False,
                    "error": "PARSE_ERROR",
                    "message": f"Failed to parse response: {str(e)}",
                    "raw_response": response.get("content"),
                    "titles": []
                }

        except Exception as e:
            logger.error(f"Error generating titles: {e}")
            return {
                "success": False,
                "error": "TITLE_GENERATION_ERROR",
                "message": str(e),
                "titles": []
            }

    async def generate_seo_meta(self, content: str, topic: Optional[str] = None) -> Dict[str, Any]:
        """
        Generate SEO title and meta description.

        Args:
            content: Content to generate SEO metadata for

        Returns:
            dict: SEO title and meta description
        """
        if not content or not content.strip():
            logger.error("Empty content provided to generate_seo_meta")
            return {
                "success": False,
                "error": "EMPTY_CONTENT",
                "message": "Content cannot be empty",
                "seo_title": None,
                "seo_description": None
            }

        try:
            logger.info(f"Generating SEO metadata for content: {content[:100]}...")

            topic_text = f"\nTopic: {topic}" if topic else ""

            prompt = f"""Generate SEO-optimized title and meta description for the following content.{topic_text}

Content:
{content}

Requirements:
- SEO title: 50-60 characters, compelling and keyword-rich
- Meta description: 150-160 characters, engaging summary with call-to-action

Provide a JSON response with the following structure:
{{
    "seo_title": "SEO optimized title",
    "seo_description": "SEO optimized meta description",
    "keywords": ["keyword1", "keyword2", "keyword3"]
}}"""

            system_prompt = "You are an SEO specialist. Generate optimized SEO metadata that follows best practices. Always respond with valid JSON."

            response = await self.client.ainvoke(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=0.6
            )

            if not response.get("success"):
                return {
                    "success": False,
                    "error": response.get("error"),
                    "message": response.get("message"),
                    "seo_title": None,
                    "seo_description": None
                }

            # Parse JSON response
            try:
                content_response = response.get("content", "")
                # Try to extract JSON from markdown code blocks if present
                if "```json" in content_response:
                    content_response = content_response.split("```json")[1].split("```")[0].strip()
                elif "```" in content_response:
                    content_response = content_response.split("```")[1].split("```")[0].strip()

                result = json.loads(content_response)

                logger.info("SEO metadata generated successfully")
                return {
                    "success": True,
                    "seo_title": result.get("seo_title"),
                    "seo_description": result.get("seo_description"),
                    "keywords": result.get("keywords", []),
                    "model": response.get("model"),
                    "usage": response.get("usage")
                }

            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse SEO metadata response: {e}")
                return {
                    "success": False,
                    "error": "PARSE_ERROR",
                    "message": f"Failed to parse response: {str(e)}",
                    "raw_response": response.get("content"),
                    "seo_title": None,
                    "seo_description": None
                }

        except Exception as e:
            logger.error(f"Error generating SEO metadata: {e}")
            return {
                "success": False,
                "error": "SEO_GENERATION_ERROR",
                "message": str(e),
                "seo_title": None,
                "seo_description": None
            }
