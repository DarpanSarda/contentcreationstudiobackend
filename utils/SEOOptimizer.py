"""
SEO Optimizer - Comprehensive SEO optimization and analysis
"""

import logging
import re
from typing import Dict, Any, List, Optional
from services.LLMService import LLMService
from utils.KeywordAnalyzer import KeywordAnalyzer
from utils.ReadabilityAnalyzer import ReadabilityAnalyzer

logger = logging.getLogger(__name__)


class SEOOptimizer:
    """
    Comprehensive SEO optimization including keyword analysis, heading structure,
    internal links, schema markup, and more.
    """
    
    def __init__(self):
        self.llm_service = LLMService()
        self.keyword_analyzer = KeywordAnalyzer()
        self.readability_analyzer = ReadabilityAnalyzer()
    
    async def optimize_content(
        self,
        content: str,
        keywords: List[str],
        topic: str,
        content_type: str = "article"
    ) -> Dict[str, Any]:
        """
        Perform comprehensive SEO optimization.
        
        Args:
            content: Content to optimize
            keywords: Target keywords
            topic: Content topic/title
            content_type: Type of content
            
        Returns:
            Dict with comprehensive SEO data
        """
        try:
            # 1. Keyword density analysis
            keyword_analysis = self.keyword_analyzer.analyze_keywords(content, keywords)
            
            # 2. Heading structure optimization
            heading_structure = await self._optimize_heading_structure(content, keywords)
            
            # 3. Readability analysis
            readability = self.readability_analyzer.calculate_readability(content)
            
            # 4. Generate meta tags
            meta_tags = await self._generate_meta_tags(content, topic, keywords)
            
            # 5. Internal link suggestions (placeholder - requires user's content database)
            internal_links = []  # Will be populated when integrated
            
            # 6. Schema markup
            schema_markup = self._generate_schema_markup(content, topic, content_type)
            
            # 7. Image alt text suggestions
            image_alt_texts = await self._generate_image_alt_texts(content, keywords)
            
            # 8. Overall SEO score
            seo_score = self._calculate_seo_score(
                keyword_analysis,
                heading_structure,
                readability,
                meta_tags
            )
            
            return {
                "success": True,
                "seo_score": seo_score,
                "keyword_analysis": keyword_analysis,
                "heading_structure": heading_structure,
                "readability": readability,
                "meta_tags": meta_tags,
                "internal_links": internal_links,
                "schema_markup": schema_markup,
                "image_alt_texts": image_alt_texts
            }
            
        except Exception as e:
            logger.error(f"SEO optimization error: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def _optimize_heading_structure(
        self,
        content: str,
        keywords: List[str]
    ) -> Dict[str, Any]:
        """
        Optimize heading structure (H1, H2, H3) with keywords.
        
        Args:
            content: Content to analyze
            keywords: Target keywords
            
        Returns:
            Dict with heading structure analysis
        """
        try:
            # Extract existing headings
            h1_matches = re.findall(r'^#\s+(.+)$', content, re.MULTILINE)
            h2_matches = re.findall(r'^##\s+(.+)$', content, re.MULTILINE)
            h3_matches = re.findall(r'^###\s+(.+)$', content, re.MULTILINE)
            
            # Check if keywords are in headings
            primary_keyword = keywords[0] if keywords else ""
            keyword_in_h1 = any(primary_keyword.lower() in h.lower() for h in h1_matches)
            keyword_in_h2 = any(primary_keyword.lower() in h.lower() for h in h2_matches)
            
            # Generate optimized headings if needed
            if not h1_matches or not keyword_in_h1:
                # Use LLM to suggest H1
                prompt = f"""Suggest an SEO-optimized H1 heading for content about: {primary_keyword}

Requirements:
- Include the primary keyword: "{primary_keyword}"
- Keep it under 60 characters
- Make it compelling and clear
- Return ONLY the heading, no explanation"""

                result = await self.llm_service.generate_content(
                    prompt=prompt,
                    system_prompt="You are an SEO expert specializing in heading optimization.",
                    options={"temperature": 0.5, "max_tokens": 50}
                )
                
                suggested_h1 = result.get("content", "").strip() if result.get("success") else None
            else:
                suggested_h1 = h1_matches[0] if h1_matches else None
            
            return {
                "success": True,
                "h1_tags": h1_matches,
                "h2_tags": h2_matches,
                "h3_tags": h3_matches,
                "keyword_in_h1": keyword_in_h1,
                "keyword_in_h2": keyword_in_h2,
                "suggested_h1": suggested_h1,
                "recommendations": self._generate_heading_recommendations(
                    h1_matches, h2_matches, h3_matches, keyword_in_h1, keyword_in_h2
                )
            }
            
        except Exception as e:
            logger.error(f"Heading structure optimization error: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def _generate_meta_tags(
        self,
        content: str,
        topic: str,
        keywords: List[str]
    ) -> Dict[str, Any]:
        """
        Generate SEO-optimized meta tags.
        
        Args:
            content: Content
            topic: Topic/title
            keywords: Target keywords
            
        Returns:
            Dict with meta tags
        """
        try:
            content_preview = " ".join(content.split()[:500])
            primary_keyword = keywords[0] if keywords else topic
            
            prompt = f"""Generate SEO-optimized meta tags for this content.

Topic: {topic}
Primary Keyword: {primary_keyword}
Content Preview: {content_preview}

Generate in JSON format:
{{
    "meta_title": "<60 chars, include primary keyword>",
    "meta_description": "<155-160 chars, compelling, include primary keyword>",
    "keywords": ["keyword1", "keyword2", ...],
    "slug": "url-friendly-slug",
    "og_title": "<Open Graph title>",
    "og_description": "<Open Graph description>"
}}"""

            result = await self.llm_service.generate_content(
                prompt=prompt,
                system_prompt="You are an SEO expert. Generate optimized meta tags.",
                options={"temperature": 0.3}
            )
            
            if not result.get("success"):
                return {"success": False}
            
            # Parse JSON
            import json
            try:
                meta_data = json.loads(result.get("content", "{}"))
            except:
                # Fallback
                meta_data = {
                    "meta_title": topic[:60],
                    "meta_description": content_preview[:160],
                    "keywords": keywords,
                    "slug": re.sub(r'[^a-z0-9]+', '-', topic.lower()).strip('-')
                }
            
            return {
                "success": True,
                **meta_data
            }
            
        except Exception as e:
            logger.error(f"Meta tag generation error: {e}")
            return {"success": False, "error": str(e)}
    
    def _generate_schema_markup(
        self,
        content: str,
        topic: str,
        content_type: str
    ) -> Dict[str, Any]:
        """
        Generate JSON-LD schema markup.
        
        Args:
            content: Content
            topic: Topic/title
            content_type: Type of content
            
        Returns:
            Schema markup dict
        """
        from datetime import datetime
        
        # Basic Article schema
        schema = {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": topic,
            "datePublished": datetime.utcnow().isoformat(),
            "dateModified": datetime.utcnow().isoformat(),
            "wordCount": len(content.split()),
            "articleBody": content[:500] + "..."  # Preview
        }
        
        return schema
    
    async def _generate_image_alt_texts(
        self,
        content: str,
        keywords: List[str]
    ) -> List[str]:
        """
        Generate SEO-friendly image alt text suggestions.
        
        Args:
            content: Content
            keywords: Target keywords
            
        Returns:
            List of alt text suggestions
        """
        try:
            # Extract context around where images might be
            sections = content.split('\n\n')[:5]  # First 5 paragraphs
            
            primary_keyword = keywords[0] if keywords else ""
            
            # Generate 3-5 alt text suggestions
            alt_texts = [
                f"{primary_keyword} illustration",
                f"{primary_keyword} example",
                f"{primary_keyword} diagram",
            ]
            
            return alt_texts
            
        except Exception as e:
            logger.error(f"Image alt text generation error: {e}")
            return []
    
    def _calculate_seo_score(
        self,
        keyword_analysis: Dict,
        heading_structure: Dict,
        readability: Dict,
        meta_tags: Dict
    ) -> Dict[str, Any]:
        """
        Calculate overall SEO score (0-100).
        
        Args:
            keyword_analysis: Keyword analysis results
            heading_structure: Heading structure results
            readability: Readability results
            meta_tags: Meta tags results
            
        Returns:
            Dict with score and breakdown
        """
        score = 0
        max_score = 100
        breakdown = {}
        
        # Keyword optimization (30 points)
        if keyword_analysis.get("success"):
            primary = keyword_analysis.get("primary_keyword", {})
            if primary.get("is_optimal"):
                score += 30
                breakdown["keywords"] = {"score": 30, "status": "excellent"}
            elif primary.get("density", 0) > 0:
                score += 15
                breakdown["keywords"] = {"score": 15, "status": "needs improvement"}
            else:
                breakdown["keywords"] = {"score": 0, "status": "poor"}
        
        # Heading structure (20 points)
        if heading_structure.get("success"):
            if heading_structure.get("keyword_in_h1"):
                score += 10
            if heading_structure.get("keyword_in_h2"):
                score += 10
            breakdown["headings"] = {"score": score - breakdown.get("keywords", {}).get("score", 0), "status": "good" if score > 15 else "fair"}
        
        # Readability (25 points)
        if readability.get("success"):
            flesch_score = readability.get("scores", {}).get("flesch_reading_ease", 0)
            if flesch_score >= 60:
                score += 25
                breakdown["readability"] = {"score": 25, "status": "excellent"}
            elif flesch_score >= 50:
                score += 15
                breakdown["readability"] = {"score": 15, "status": "good"}
            else:
                score += 5
                breakdown["readability"] = {"score": 5, "status": "needs improvement"}
        
        # Meta tags (25 points)
        if meta_tags.get("success"):
            score += 25
            breakdown["meta_tags"] = {"score": 25, "status": "complete"}
        
        # Overall rating
        if score >= 80:
            rating = "Excellent"
        elif score >= 60:
            rating = "Good"
        elif score >= 40:
            rating = "Fair"
        else:
            rating = "Needs Improvement"
        
        return {
            "total_score": score,
            "max_score": max_score,
            "percentage": round((score / max_score) * 100, 1),
            "rating": rating,
            "breakdown": breakdown
        }
    
    @staticmethod
    def _generate_heading_recommendations(
        h1_tags: List[str],
        h2_tags: List[str],
        h3_tags: List[str],
        keyword_in_h1: bool,
        keyword_in_h2: bool
    ) -> List[str]:
        """Generate heading structure recommendations."""
        recommendations = []
        
        if not h1_tags:
            recommendations.append("Add an H1 heading with your primary keyword")
        elif not keyword_in_h1:
            recommendations.append("Include primary keyword in H1 heading")
        
        if len(h2_tags) < 2:
            recommendations.append("Add more H2 subheadings for better structure (target: 3-5)")
        
        if not keyword_in_h2:
            recommendations.append("Include primary keyword in at least one H2 heading")
        
        if len(h2_tags) > 0 and len(h3_tags) == 0:
            recommendations.append("Consider adding H3 tags under H2 sections for deeper structure")
        
        if not recommendations:
            recommendations.append("✓ Good heading structure!")
        
        return recommendations
