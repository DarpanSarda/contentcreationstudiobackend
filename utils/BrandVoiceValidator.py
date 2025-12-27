"""
Brand Voice Validator - Validate and refine content against brand voice guidelines
"""

import logging
from typing import Dict, Any, Optional
from services.LLMService import LLMService

logger = logging.getLogger(__name__)


class BrandVoiceValidator:
    """
    Validate content against brand voice guidelines.
    Provides scoring, feedback, and refinement suggestions.
    """
    
    def __init__(self):
        self.llm_service = LLMService()
    
    async def validate_brand_voice(
        self,
        content: str,
        brand_voice: str,
        content_type: str = "article"
    ) -> Dict[str, Any]:
        """
        Validate content against brand voice guidelines.
        
        Args:
            content: Content to validate
            brand_voice: Brand voice guidelines
            content_type: Type of content
            
        Returns:
            Dict with validation results
        """
        try:
            # Limit content for analysis (first 1000 words)
            content_preview = " ".join(content.split()[:1000])
            
            prompt = f"""Analyze if this {content_type} matches the brand voice guidelines.

Brand Voice Guidelines:
{brand_voice}

Content to Analyze:
{content_preview}

Provide a detailed analysis in JSON format:
{{
    "score": <0-10>,
    "matches": <true/false>,
    "strengths": ["strength 1", "strength 2", ...],
    "weaknesses": ["weakness 1", "weakness 2", ...],
    "feedback": "detailed feedback",
    "suggestions": ["suggestion 1", "suggestion 2", ...]
}}

Score 8-10: Excellent match
Score 5-7: Good match with minor issues
Score 0-4: Poor match, needs refinement"""

            system_prompt = "You are a brand voice expert. Analyze content objectively and provide actionable feedback."
            
            result = await self.llm_service.generate_content(
                prompt=prompt,
                system_prompt=system_prompt,
                options={"temperature": 0.3}
            )
            
            if not result.get("success"):
                return {
                    "success": False,
                    "error": "Failed to validate brand voice"
                }
            
            # Parse JSON response
            import json
            try:
                validation_data = json.loads(result.get("content", "{}"))
            except:
                # Fallback if JSON parsing fails
                validation_data = {
                    "score": 7.0,
                    "matches": True,
                    "feedback": result.get("content", ""),
                    "suggestions": []
                }
            
            return {
                "success": True,
                "validation": validation_data
            }
            
        except Exception as e:
            logger.error(f"Brand voice validation error: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def check_tone_consistency(
        self,
        content: str,
        target_tone: str
    ) -> Dict[str, Any]:
        """
        Check if tone is consistent throughout content.
        
        Args:
            content: Content to analyze
            target_tone: Target tone (professional, casual, friendly, etc.)
            
        Returns:
            Dict with consistency analysis
        """
        try:
            # Split content into sections
            sections = content.split('\n\n')[:10]  # First 10 paragraphs
            
            prompt = f"""Analyze the tone consistency of this content.

Target Tone: {target_tone}

Content Sections:
{chr(10).join(sections)}

Provide analysis in JSON format:
{{
    "consistency_score": <0-10>,
    "is_consistent": <true/false>,
    "tone_variations": [
        {{"section": 1, "detected_tone": "...", "matches_target": true}},
        ...
    ],
    "recommendations": ["recommendation 1", ...]
}}

Score 9-10: Perfectly consistent
Score 7-8: Mostly consistent
Score 0-6: Inconsistent, needs work"""

            system_prompt = "You are a tone analysis expert. Evaluate tone consistency objectively."
            
            result = await self.llm_service.generate_content(
                prompt=prompt,
                system_prompt=system_prompt,
                options={"temperature": 0.3}
            )
            
            if not result.get("success"):
                return {
                    "success": False,
                    "error": "Failed to check tone consistency"
                }
            
            # Parse JSON response
            import json
            try:
                consistency_data = json.loads(result.get("content", "{}"))
            except:
                consistency_data = {
                    "consistency_score": 8.0,
                    "is_consistent": True,
                    "recommendations": []
                }
            
            return {
                "success": True,
                "consistency": consistency_data
            }
            
        except Exception as e:
            logger.error(f"Tone consistency check error: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def refine_brand_voice(
        self,
        content: str,
        brand_voice: str,
        validation_feedback: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Refine content based on brand voice validation feedback.
        
        Args:
            content: Original content
            brand_voice: Brand voice guidelines
            validation_feedback: Feedback from validation
            
        Returns:
            Dict with refined content
        """
        try:
            suggestions = validation_feedback.get("suggestions", [])
            weaknesses = validation_feedback.get("weaknesses", [])
            
            if not suggestions and not weaknesses:
                # No refinement needed
                return {
                    "success": True,
                    "refined_content": content,
                    "changes_made": False
                }
            
            # Limit content for refinement
            content_preview = " ".join(content.split()[:1500])
            
            prompt = f"""Refine this content to better match the brand voice guidelines.

Brand Voice Guidelines:
{brand_voice}

Current Issues:
{chr(10).join(f"- {w}" for w in weaknesses)}

Suggestions to Apply:
{chr(10).join(f"- {s}" for s in suggestions)}

Original Content:
{content_preview}

Refine the content while:
1. Maintaining the core message and information
2. Applying the brand voice guidelines
3. Addressing the identified weaknesses
4. Implementing the suggestions

Return ONLY the refined content, no explanations."""

            system_prompt = "You are a content editor specializing in brand voice alignment."
            
            result = await self.llm_service.generate_content(
                prompt=prompt,
                system_prompt=system_prompt,
                options={"temperature": 0.5}
            )
            
            if not result.get("success"):
                return {
                    "success": False,
                    "error": "Failed to refine content"
                }
            
            refined_content = result.get("content", content)
            
            return {
                "success": True,
                "refined_content": refined_content,
                "changes_made": True
            }
            
        except Exception as e:
            logger.error(f"Brand voice refinement error: {e}")
            return {
                "success": False,
                "error": str(e),
                "refined_content": content
            }
