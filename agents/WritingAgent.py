"""
Writing Agent for content generation
"""


import logging
import json
import uuid
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime
from services.ContentService import ContentService
from services.LLMService import LLMService
from services.SearchService import SearchManager
from services.EmbeddingService import EmbeddingService
from services.BrandVoiceService import BrandVoiceService
from utils.BrandVoiceValidator import BrandVoiceValidator
from utils.SEOOptimizer import SEOOptimizer
from utils.SEOContentOptimizer import SEOContentOptimizer

logger = logging.getLogger(__name__)

class WritingAgent:
    """
    AI-powered content writing agent.

    Features:
    - Research-based content generation
    - Brand voice customization
    - Outline generation
    - Grammar and tone improvement
    - SEO optimization
    - Vector storage for semantic search
    """

    def __init__(self):
        # Use ServiceManager for shared service instances
        from utils.ServiceManager import get_services
        services = get_services()
        
        self.content_service = services.content
        self.llm_service = services.llm
        self.embedding_service = services.embedding
        self.brand_voice_service = BrandVoiceService()  # Keep separate (has state)
        self.brand_voice_validator = BrandVoiceValidator()
        self.seo_optimizer = SEOOptimizer()
        self.seo_content_optimizer = SEOContentOptimizer()



    async def write(self, research_id: Optional[int], user_id: int, options: Dict[str, Any]) -> Dict[str, Any]:
        """
        Main writing function - orchestrates content generation pipeline.

        Args:
            research_id: Optional research content ID to base content on
            user_id: User ID
            options: Writing options:
                - content_type: Type of content (article, blog, social, etc.)
                - tone: Writing tone (professional, casual, friendly, etc.)
                - topic: Topic or title if no research provided
                - length: Content length (short, medium, long)
                - include_seo: Whether to generate SEO metadata
                - use_brand_voice: Whether to use user's brand voice

        Returns:
            Dict with success status, content_id, and content data
        """
        try:
            logger.info(f"Starting content writing for user {user_id}")

            # Step 1: Get research data if provided
            research_data = None
            if research_id:
                research_result = await self._get_research_data(research_id, user_id)
                if not research_result.get("success"):
                    return research_result
                research_data = research_result.get("data")
                logger.info(f"Retrieved research data: {research_id}")

            # Step 2: Get brand voice examples (optional)
            brand_voice = None
            if options.get("use_brand_voice", False):
                voice_result = await self._get_brand_voice(user_id)
                if voice_result.get("success"):
                    brand_voice = voice_result.get("examples")
                    logger.info(f"Retrieved {len(brand_voice) if brand_voice else 0} brand voice examples")

            # Step 3: Generate content outline
            logger.info("Generating content outline...")
            outline_result = await self._generate_outline(research_data, options, brand_voice)
            if not outline_result.get("success"):
                return {
                    "success": False,
                    "error": "OUTLINE_GENERATION_FAILED",
                    "message": outline_result.get("message", "Failed to generate outline")
                }
            outline = outline_result.get("outline")
            logger.info("Content outline generated successfully")

            # Step 4: Generate full content
            logger.info("Generating full content...")
            content_result = await self._generate_content(outline, research_data, options, brand_voice)
            if not content_result.get("success"):
                return {
                    "success": False,
                    "error": "CONTENT_GENERATION_FAILED",
                    "message": content_result.get("message", "Failed to generate content")
                }
            content = content_result.get("content")
            logger.info("Content generated successfully")

            # Step 5: Improve content (grammar and tone)
            logger.info("Improving content quality...")
            improve_result = await self._improve_content(content, options.get("tone"))
            if improve_result.get("success"):
                content = improve_result.get("improved_content", content)
                logger.info("Content improved successfully")

            # Step 6: Validate brand voice (if enabled)
            brand_voice_validation = None
            if brand_voice and options.get("validate_brand_voice", True):
                logger.info("Validating brand voice...")
                validation_result = await self.brand_voice_validator.validate_brand_voice(
                    content, brand_voice, options.get("content_type", "article")
                )
                if validation_result.get("success"):
                    brand_voice_validation = validation_result.get("validation")
                    logger.info(f"Brand voice score: {brand_voice_validation.get('score', 0)}/10")
                    
                    # Auto-refine if score is low
                    if brand_voice_validation.get("score", 10) < 7.0 and options.get("auto_refine", False):
                        logger.info("Refining content to match brand voice...")
                        refine_result = await self.brand_voice_validator.refine_brand_voice(
                            content, brand_voice, brand_voice_validation
                        )
                        if refine_result.get("success") and refine_result.get("changes_made"):
                            content = refine_result.get("refined_content", content)
                            logger.info("Content refined successfully")

            # Step 7: Comprehensive SEO optimization (optional)
            seo_data = None
            if options.get("include_seo", True):
                logger.info("Performing comprehensive SEO optimization...")
                keywords = options.get("keywords", [options.get("topic", "")])
                
                # Ensure keywords is a list
                if isinstance(keywords, str):
                    keywords = [keywords]
                
                primary_keyword = keywords[0] if keywords else options.get("topic", "")
                secondary_keywords = keywords[1:5] if len(keywords) > 1 else []
                
                # Step 7a: Optimize content structure (title, headings, keyword density)
                if options.get("optimize_content_seo", True):
                    logger.info("Optimizing content structure for SEO...")
                    content_opt_result = await self.seo_content_optimizer.optimize_content_for_seo(
                        content,
                        primary_keyword,
                        secondary_keywords,
                        user_id
                    )
                    
                    if content_opt_result.get("success"):
                        content = content_opt_result.get("optimized_content", content)
                        logger.info("Content structure optimized for SEO")
                
                # Step 7b: Analyze SEO metrics
                seo_result = await self.seo_optimizer.optimize_content(
                    content,
                    keywords,
                    options.get("topic", "Untitled"),
                    options.get("content_type", "article")
                )
                if seo_result.get("success"):
                    seo_data = seo_result
                    logger.info(f"SEO score: {seo_data.get('seo_score', {}).get('percentage', 0)}%")

            # Step 8: Prepare content data
            content_data = {
                "title": outline.get("title") or options.get("topic", "Untitled"),
                "content": content,
                "outline": outline,
                "content_type": options.get("content_type", "article"),
                "tone": options.get("tone", "professional"),
                "length": options.get("length", "medium"),
                "research_id": research_id,
                "seo": seo_data,
                "brand_voice_validation": brand_voice_validation,
                "word_count": len(content.split()),
                "generated_at": datetime.utcnow().isoformat()
            }

            # Step 9: Save to database
            logger.info("Saving content to database...")
            save_result = await self._save_content(content_data, user_id, research_id)
            if not save_result.get("success"):
                return {
                    "success": False,
                    "error": "SAVE_FAILED",
                    "message": save_result.get("message", "Failed to save content")
                }
            content_id = save_result.get("content_id")
            logger.info(f"Content saved with ID: {content_id}")

            # Step 10: Store embedding in Qdrant
            logger.info("Storing content embedding...")
            await self._store_embedding(content_data, content_id, user_id)

            logger.info(f"Content writing completed successfully: {content_id}")

            return {
                "success": True,
                "content_id": content_id,
                "content_data": content_data,
                "metadata": {
                    "word_count": content_data["word_count"],
                    "has_seo": seo_data is not None,
                    "seo_score": seo_data.get("seo_score", {}).get("percentage", 0) if seo_data else 0,
                    "used_research": research_id is not None,
                    "used_brand_voice": brand_voice is not None,
                    "brand_voice_score": brand_voice_validation.get("score", 0) if brand_voice_validation else 0
                }
            }

        except Exception as e:
            logger.error(f"Error in write pipeline: {e}")
            return {
                "success": False,
                "error": "WRITING_ERROR",
                "message": f"Failed to generate content: {str(e)}"
            }

    async def _get_research_data(self, research_id: int, user_id: int) -> Dict[str, Any]:
        """
        Get research data from database.

        Args:
            research_id: Research content ID
            user_id: User ID for ownership verification

        Returns:
            Dict with success status and research data
        """
        try:
            # Get research from content service
            content = self.content_service.get_content_by_id(research_id)

            if not content:
                return {
                    "success": False,
                    "error": "NOT_FOUND",
                    "message": "Research not found"
                }

            # Verify ownership
            if content.get("user_id") != user_id:
                return {
                    "success": False,
                    "error": "FORBIDDEN",
                    "message": "Access denied to this research"
                }

            # Verify content type
            if content.get("content_type") != "research":
                return {
                    "success": False,
                    "error": "INVALID_TYPE",
                    "message": "Content is not research"
                }

            # Parse research data
            try:
                research_data = json.loads(content.get("body", "{}"))
            except json.JSONDecodeError:
                return {
                    "success": False,
                    "error": "PARSE_ERROR",
                    "message": "Failed to parse research data"
                }

            return {
                "success": True,
                "data": research_data
            }

        except Exception as e:
            logger.error(f"Error getting research data: {e}")
            return {
                "success": False,
                "error": "DATABASE_ERROR",
                "message": f"Failed to retrieve research: {str(e)}"
            }

    async def _get_brand_voice(self, user_id: int, limit: int = 3) -> Dict[str, Any]:
        """
        Get brand voice settings from database.
        
        Args:
            user_id: User ID
            limit: Not used (kept for compatibility)
            
        Returns:
            Dict with success status and brand voice text for prompts
        """
        try:
            # Get brand voice settings from database using BrandVoiceService
            brand_voice_text = self.brand_voice_service.get_brand_voice_for_prompt(user_id)
            
            if not brand_voice_text:
                logger.info(f"No brand voice configured for user {user_id}")
                return {
                    "success": True,
                    "examples": None
                }
            
            logger.info(f"Retrieved brand voice settings for user {user_id}")
            
            return {
                "success": True,
                "examples": brand_voice_text  # Return as string for prompt
            }
        
        except Exception as e:
            logger.error(f"Error getting brand voice: {e}")
            return {
                "success": False,
                "message": f"Failed to get brand voice: {str(e)}"
            }


    async def _generate_outline(
        self,
        research_data: Optional[Dict[str, Any]],
        options: Dict[str, Any],
        brand_voice: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Generate content outline using LLM.

        Args:
            research_data: Optional research data
            options: Writing options (topic, content_type, tone, length)
            brand_voice: Optional brand voice examples

        Returns:
            Dict with success status and outline
        """
        try:
            # Prepare context
            context_parts = []

            # Add research context
            if research_data:
                context_parts.append(f"Research Topic: {research_data.get('topic')}")
                context_parts.append(f"\nResearch Summary:\n{research_data.get('summary')}")

                if research_data.get('key_findings'):
                    findings = "\n".join([f"- {f}" for f in research_data.get('key_findings', [])])
                    context_parts.append(f"\nKey Findings:\n{findings}")

            # Add brand voice context
            if brand_voice:
                # Brand voice is now a formatted string from BrandVoiceService
                context_parts.append(f"\n\nBrand Voice Guidelines:\n{brand_voice}")

            context = "\n".join(context_parts) if context_parts else ""

            # Create prompt
            topic = options.get("topic", research_data.get("topic") if research_data else "")
            content_type = options.get("content_type", "article")
            tone = options.get("tone", "professional")
            length = options.get("length", "medium")

            length_guide = {
                "short": "3-5 sections, brief and concise",
                "medium": "5-8 sections, comprehensive",
                "long": "8-12 sections, detailed and thorough"
            }

            prompt = f"""Create a detailed outline for a {content_type} about: {topic}

Content Requirements:
- Tone: {tone}
- Length: {length} ({length_guide.get(length, 'medium length')})
- Type: {content_type}

{context}

Generate a structured outline in JSON format with:
- title: Catchy title for the content
- sections: Array of sections, each with:
  - heading: Section heading
  - key_points: Array of 2-4 key points to cover
  - purpose: Brief description of section's purpose

Make the outline comprehensive, logical, and engaging."""

            # Generate outline using LLM
            result = await self.llm_service.generate_content(
                prompt=prompt,
                options={
                    "temperature": 0.7,
                    "max_tokens": 1500
                }
            )

            if not result.get("success"):
                return {
                    "success": False,
                    "message": "Failed to generate outline"
                }

            # Parse outline
            outline_text = result.get("content", "")

            # Try to extract JSON
            try:
                if "```json" in outline_text:
                    outline_text = outline_text.split("```json")[1].split("```")[0].strip()
                elif "```" in outline_text:
                    outline_text = outline_text.split("```")[1].split("```")[0].strip()

                outline = json.loads(outline_text)
            except json.JSONDecodeError:
                logger.warning("Failed to parse outline as JSON, using text format")
                # Fallback: structure the text response
                outline = {
                    "title": topic,
                    "sections": [
                        {
                            "heading": "Main Content",
                            "key_points": [outline_text],
                            "purpose": "Content body"
                        }
                    ]
                }

            return {
                "success": True,
                "outline": outline
            }

        except Exception as e:
            logger.error(f"Error generating outline: {e}")
            return {
                "success": False,
                "message": f"Failed to generate outline: {str(e)}"
            }

    async def _generate_content(
        self,
        outline: Dict[str, Any],
        research_data: Optional[Dict[str, Any]],
        options: Dict[str, Any],
        brand_voice: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Generate full content based on outline.

        Args:
            outline: Content outline
            research_data: Optional research data
            options: Writing options
            brand_voice: Optional brand voice examples

        Returns:
            Dict with success status and content
        """
        try:
            # Prepare context
            context_parts = []

            # Add research sources
            if research_data and research_data.get("sources"):
                sources_text = "\n\n".join([
                    f"Source: {s.get('title')}\n{s.get('snippet')}"
                    for s in research_data.get("sources", [])[:5]
                ])
                context_parts.append(f"Research Sources:\n{sources_text}")

            # Add brand voice guidance
            if brand_voice:
                # Brand voice is a formatted string with guidelines
                context_parts.append(f"\n\nBrand Voice Guidelines:\n{brand_voice}")

            context = "\n\n".join(context_parts) if context_parts else ""

            # Create prompt
            tone = options.get("tone", "professional")
            content_type = options.get("content_type", "article")

            outline_text = json.dumps(outline, indent=2)

            prompt = f"""Write a complete {content_type} following this outline:

{outline_text}

Writing Guidelines:
- Tone: {tone}
- Type: {content_type}
- Make it engaging, well-structured, and informative
- Use clear paragraphs and transitions
- Include relevant examples and insights
- Write in a natural, flowing style

{context}

Generate the full content with proper formatting (use markdown for structure)."""

            # Generate content using LLM
            result = await self.llm_service.generate_content(
                prompt=prompt,
                options={
                    "temperature": 0.7,
                    "max_tokens": 3000
                }
            )

            if not result.get("success"):
                return {
                    "success": False,
                    "message": "Failed to generate content"
                }

            content = result.get("content", "")

            return {
                "success": True,
                "content": content
            }

        except Exception as e:
            logger.error(f"Error generating content: {e}")
            return {
                "success": False,
                "message": f"Failed to generate content: {str(e)}"
            }

    async def _improve_content(self, content: str, target_tone: Optional[str] = None) -> Dict[str, Any]:
        """
        Improve content by checking grammar and tone.

        Args:
            content: Content to improve
            target_tone: Target tone (optional)

        Returns:
            Dict with success status and improved content
        """
        try:
            # Check grammar
            grammar_result = await self.llm_service.check_grammar(content)

            improved_content = content
            has_grammar_errors = False

            if grammar_result.get("success"):
                grammar_data = grammar_result.get("grammar_check", {})
                has_grammar_errors = grammar_data.get("has_errors", False)

                if has_grammar_errors:
                    corrected = grammar_data.get("corrected_text")
                    if corrected:
                        improved_content = corrected
                        logger.info("Grammar corrections applied")

            # Analyze tone
            if target_tone:
                tone_result = await self.llm_service.analyze_tone(improved_content)

                if tone_result.get("success"):
                    tone_data = tone_result.get("tone_analysis", {})
                    detected_tone = tone_data.get("primary_tone")

                    logger.info(f"Detected tone: {detected_tone}, Target: {target_tone}")

                    # Note: We don't auto-adjust tone, just log for awareness
                    # Tone adjustment could be added in future if needed

            return {
                "success": True,
                "improved_content": improved_content,
                "had_grammar_errors": has_grammar_errors
            }

        except Exception as e:
            logger.error(f"Error improving content: {e}")
            return {
                "success": False,
                "message": f"Failed to improve content: {str(e)}"
            }

    async def _generate_seo(self, content: str, topic: Optional[str] = None) -> Dict[str, Any]:
        """
        Generate SEO metadata.

        Args:
            content: Content to generate SEO for
            topic: Optional topic/title

        Returns:
            Dict with success status and SEO data
        """
        try:
            # Use first 500 words for SEO generation
            content_preview = " ".join(content.split()[:500])

            result = await self.llm_service.generate_seo_meta(content_preview, topic)

            if not result.get("success"):
                return {
                    "success": False,
                    "message": "Failed to generate SEO metadata"
                }

            seo_data = result.get("seo_meta", {})

            return {
                "success": True,
                "seo": seo_data
            }

        except Exception as e:
            logger.error(f"Error generating SEO: {e}")
            return {
                "success": False,
                "message": f"Failed to generate SEO: {str(e)}"
            }

    async def _save_content(
        self,
        content_data: Dict[str, Any],
        user_id: int,
        research_id: Optional[int]
    ) -> Dict[str, Any]:
        """
        Save content to database.

        Args:
            content_data: Content data to save
            user_id: User ID
            research_id: Optional research ID

        Returns:
            Dict with success status and content_id
        """
        try:
            # Prepare content for database
            title = content_data.get("title", "Untitled")
            content_type = content_data.get("content_type", "article")

            # Store full content data as JSON in body
            body = json.dumps(content_data)

            # Create metadata
            metadata = {
                "word_count": content_data.get("word_count"),
                "tone": content_data.get("tone"),
                "length": content_data.get("length"),
                "research_id": research_id,
                "has_seo": content_data.get("seo") is not None
            }

            content_data = {
                "title": title,
                "body": body,
                "content_type": content_type,
                "status": "completed",
            }
            # Save to database
            result = self.content_service.create_content(
                user_id=user_id,
                content_data=content_data
            )

            if not result.get("success"):
                return {
                    "success": False,
                    "message": result.get("message", "Failed to save content")
                }

            print(f"Saved content result: {result}")
            content_id = result["content"]["id"] if result.get("content") else None
            print(f"Extracted content ID: {content_id}")
            return {
                "success": True,
                "content_id": content_id
            }

        except Exception as e:
            logger.error(f"Error saving content: {e}")
            return {
                "success": False,
                "message": f"Failed to save content: {str(e)}"
            }

    async def _store_embedding(
        self,
        content_data: Dict[str, Any],
        content_id: int,
        user_id: int
    ) -> bool:
        """
        Store content embedding (DISABLED - Qdrant not currently used).
        Kept for future semantic search implementation.
        
        Args:
            content_data: Content data
            content_id: Content ID
            user_id: User ID

        Returns:
            True (no-op)
        """
        # Qdrant storage disabled - return success without storing
        logger.debug(f"Embedding storage skipped for content {content_id} (Qdrant disabled)")
        return True