"""
SEO Content Optimizer - Optimizes actual content for SEO, not just metadata
"""

import logging
import re
from typing import Dict, Any, List, Optional
from services.LLMService import LLMService

logger = logging.getLogger(__name__)


class SEOContentOptimizer:
    """
    Optimize content structure and text for SEO.
    Fixes titles, headings, keyword density, and content structure.
    """
    
    def __init__(self):
        self.llm_service = LLMService()
    
    async def optimize_content_for_seo(
        self,
        content: str,
        primary_keyword: str,
        secondary_keywords: List[str],
        user_id: int
    ) -> Dict[str, Any]:
        """
        Optimize content for SEO by rewriting title, headings, and improving keyword usage.
        
        Args:
            content: Original content
            primary_keyword: Primary target keyword
            secondary_keywords: Secondary keywords
            user_id: User ID for LLM service
            
        Returns:
            Dict with optimized content and changes made
        """
        try:
            # Step 1: Generate SEO-optimized title
            optimized_title = await self._optimize_title(content, primary_keyword, user_id)
            
            # Step 2: Optimize headings
            optimized_headings = await self._optimize_headings(content, primary_keyword, secondary_keywords, user_id)
            
            # Step 3: Optimize keyword density in content
            optimized_content = await self._optimize_keyword_density(
                content, 
                primary_keyword, 
                secondary_keywords,
                optimized_title,
                optimized_headings,
                user_id
            )
            
            # Step 4: Add meta description
            meta_description = await self._generate_meta_description(optimized_content, primary_keyword, user_id)
            
            return {
                "success": True,
                "optimized_content": optimized_content,
                "optimized_title": optimized_title,
                "optimized_headings": optimized_headings,
                "meta_description": meta_description,
                "changes_made": {
                    "title_changed": True,
                    "headings_optimized": len(optimized_headings),
                    "keyword_density_improved": True
                }
            }
            
        except Exception as e:
            logger.error(f"SEO content optimization error: {e}")
            return {
                "success": False,
                "error": str(e),
                "optimized_content": content
            }
    
    async def _optimize_title(self, content: str, primary_keyword: str, user_id: int) -> str:
        """Generate SEO-optimized H1 title with primary keyword."""
        try:
            # Extract current title (check for H1 first, then H2)
            h1_match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
            h2_match = re.search(r'^##\s+(.+)$', content, re.MULTILINE)
            current_title = h1_match.group(1) if h1_match else (h2_match.group(1) if h2_match else "Untitled")
            
            self.llm_service.user_id = user_id
            
            prompt = f"""Create an SEO-optimized H1 title for this content.

Primary Keyword: {primary_keyword}
Current Title: {current_title}

CRITICAL Requirements:
1. MUST start with the primary keyword (exact match)
2. Keep it under 60 characters
3. Make it compelling and click-worthy
4. Include year if in keyword
5. This will be the ONLY H1 on the page

Good Examples:
- "{primary_keyword}: Complete Guide"
- "{primary_keyword} - Expert Tips & Trends"
- "{primary_keyword} | Everything You Need to Know"

BAD Examples (don't do this):
- "Elevating Spaces: {primary_keyword}" ❌ (keyword not first)
- "The Ultimate Guide to {primary_keyword}" ❌ (keyword not first)

Return ONLY the H1 title, nothing else."""

            result = await self.llm_service.generate_content(
                prompt=prompt,
                options={"temperature": 0.5, "max_tokens": 80}
            )
            
            if result.get("success"):
                optimized_title = result.get("content", "").strip().strip('"\'')
                # Ensure it starts with keyword
                if not optimized_title.lower().startswith(primary_keyword.lower().split()[0]):
                    optimized_title = f"{primary_keyword}: {optimized_title}"
                return optimized_title
            
            # Fallback: ensure keyword is first
            return f"{primary_keyword}: {current_title}"
            
        except Exception as e:
            logger.error(f"Title optimization error: {e}")
            return f"{primary_keyword}: Complete Guide"
    
    async def _optimize_headings(
        self,
        content: str,
        primary_keyword: str,
        secondary_keywords: List[str],
        user_id: int
    ) -> List[Dict[str, str]]:
        """Optimize H2 and H3 headings with SEMANTIC SEO - not keyword stuffing."""
        try:
            # Extract current headings (H2 and H3 only, NOT H1)
            h2_matches = re.findall(r'^##\s+(.+)$', content, re.MULTILINE)
            h3_matches = re.findall(r'^###\s+(.+)$', content, re.MULTILINE)
            
            current_headings = [{"level": "h2", "text": h} for h in h2_matches]
            current_headings.extend([{"level": "h3", "text": h} for h in h3_matches])
            
            if not current_headings:
                return []
            
            self.llm_service.user_id = user_id
            
            headings_text = "\n".join([f"{h['level'].upper()}: {h['text']}" for h in current_headings])
            
            prompt = f"""Optimize these H2/H3 headings using SEMANTIC SEO (not keyword stuffing).

Primary Keyword: {primary_keyword}
Secondary Keywords: {', '.join(secondary_keywords[:3])}

Current Headings:
{headings_text}

CRITICAL RULES (Google 2025+ Best Practices):
1. Use exact keyword "{primary_keyword}" in ONLY 1-2 H2 headings (not all!)
2. Other headings use SEMANTIC VARIATIONS:
   - "trends in [topic]"
   - "evolution of [topic]"
   - "future [topic]"
   - "modern [topic] innovation"
3. Keep headings clear and scannable
4. NO keyword stuffing patterns
5. Natural, human-first language

GOOD Examples:
- "{primary_keyword}" ✅ (once is enough)
- "Materials and Sensory Design" ✅ (no keyword needed)
- "The Tactile Renaissance" ✅ (descriptive, no keyword)
- "Sustainability in Modern Furniture" ✅ (semantic variation)

BAD Examples:
- "{primary_keyword} - Part 1" ❌ (repetitive)
- "Understanding {primary_keyword}" ❌ (forced keyword)
- "{primary_keyword}: The Details" ❌ (keyword stuffing)

Return as JSON array:
[
  {{"level": "h2", "original": "...", "optimized": "..."}},
  ...
]"""

            result = await self.llm_service.generate_content(
                prompt=prompt,
                options={"temperature": 0.5, "max_tokens": 600}
            )
            
            if result.get("success"):
                import json
                content_text = result.get("content", "")
                
                # Extract JSON from markdown if needed
                if "```json" in content_text:
                    content_text = content_text.split("```json")[1].split("```")[0].strip()
                elif "```" in content_text:
                    content_text = content_text.split("```")[1].split("```")[0].strip()
                
                optimized_headings = json.loads(content_text)
                
                # Verify we don't have keyword in too many headings (max 2)
                keyword_count = sum(1 for h in optimized_headings if primary_keyword.lower() in h.get('optimized', '').lower())
                if keyword_count > 2:
                    logger.warning(f"Keyword in {keyword_count} headings - reducing to avoid stuffing")
                    # Remove keyword from excess headings
                    count = 0
                    for h in optimized_headings:
                        if primary_keyword.lower() in h.get('optimized', '').lower():
                            count += 1
                            if count > 2:
                                # Remove keyword, keep rest of heading
                                h['optimized'] = h['optimized'].replace(primary_keyword, '').replace(':', '').strip()
                
                return optimized_headings
            
            return current_headings
            
        except Exception as e:
            logger.error(f"Heading optimization error: {e}")
            return []
    
    async def _optimize_keyword_density(
        self,
        content: str,
        primary_keyword: str,
        secondary_keywords: List[str],
        optimized_title: str,
        optimized_headings: List[Dict],
        user_id: int
    ) -> str:
        """Optimize content with SEMANTIC SEO - natural keyword usage, not stuffing."""
        try:
            # Count current keyword occurrences
            content_lower = content.lower()
            primary_count = content_lower.count(primary_keyword.lower())
            word_count = len(content.split())
            current_density = (primary_count / word_count) * 100 if word_count > 0 else 0
            
            # Target: 3-5 mentions total (0.8-1.5% density for 1000+ word content)
            # This is NATURAL, not stuffing
            self.llm_service.user_id = user_id
            
            # Generate semantic variations
            keyword_parts = primary_keyword.split()
            semantic_variations = [
                f"{keyword_parts[0]} {keyword_parts[1]} trends" if len(keyword_parts) > 1 else primary_keyword,
                f"evolution of {keyword_parts[0]} {keyword_parts[1]}" if len(keyword_parts) > 1 else f"evolution of {primary_keyword}",
                f"future {keyword_parts[0]} {keyword_parts[1]}" if len(keyword_parts) > 1 else f"future {primary_keyword}",
                f"modern {keyword_parts[0]} innovation" if len(keyword_parts) > 1 else f"modern {primary_keyword}",
                f"next-generation {keyword_parts[0]}" if len(keyword_parts) > 0 else primary_keyword
            ]
            
            prompt = f"""Rewrite this content using SEMANTIC SEO (not keyword stuffing).

Primary Keyword: {primary_keyword}

CRITICAL RULES (Google 2025+ Best Practices):
1. Use exact keyword ONLY 3-5 times total:
   - Once in H1 (already done)
   - Once in first paragraph
   - Once in ONE H2 heading (already done)
   - Once in conclusion
   - Maybe once more in body (optional)

2. Use SEMANTIC VARIATIONS everywhere else:
   {chr(10).join(f'   - {v}' for v in semantic_variations[:5])}

3. READABILITY FIRST:
   - Shorter sentences (15-20 words average)
   - Simple, clear language (Flesch 60-70)
   - Active voice
   - Scannable paragraphs
   - Natural flow

4. NO KEYWORD STUFFING:
   - Don't force keyword into every sentence
   - Don't repeat exact phrase in headings
   - Let semantic variations carry the topic
   - Write for humans, not robots

Original Content:
{content[:2500]}...

GOOD Example (Natural):
"Understanding how furniture design evolves in 2026 helps brands stay ahead. Today's furniture landscape is shaped by shifting consumer values, emerging technology, and a growing demand for sustainability. Modern furniture innovation focuses on..."

BAD Example (Stuffing):
"How furniture design evolves in 2026 is important. In 2026, how furniture design evolves shows that how furniture design evolves in 2026 requires..."

Return rewritten content (natural, semantic, readable)."""

            result = await self.llm_service.generate_content(
                prompt=prompt,
                options={"temperature": 0.6, "max_tokens": 3500}
            )
            
            if result.get("success"):
                optimized_content = result.get("content", content)
                # Apply title and headings
                final_content = self._apply_title_and_headings(optimized_content, optimized_title, optimized_headings)
                
                # Verify we didn't over-optimize
                final_count = final_content.lower().count(primary_keyword.lower())
                if final_count > 8:
                    logger.warning(f"Keyword appears {final_count} times - may be over-optimized")
                
                return final_content
            
            return self._apply_title_and_headings(content, optimized_title, optimized_headings)
            
        except Exception as e:
            logger.error(f"Semantic SEO optimization error: {e}")
            return content
    
    def _apply_title_and_headings(
        self,
        content: str,
        optimized_title: str,
        optimized_headings: List[Dict]
    ) -> str:
        """Apply optimized H1 title and H2/H3 headings to content."""
        try:
            # Ensure there's exactly ONE H1 at the start
            # Remove any existing H1
            content = re.sub(r'^#\s+.+$', '', content, flags=re.MULTILINE)
            # Remove any H2 that might be acting as title
            first_h2 = re.search(r'^##\s+(.+)$', content, re.MULTILINE)
            if first_h2 and 'introduction' in first_h2.group(1).lower():
                content = re.sub(r'^##\s+.+$', '', content, count=1, flags=re.MULTILINE)
            
            # Add H1 at the very beginning
            content = f'# {optimized_title}\n\n' + content.lstrip()
            
            # Replace H2/H3 headings
            for heading in optimized_headings:
                level = heading.get('level', 'h2')
                original = heading.get('original', heading.get('text', ''))
                optimized = heading.get('optimized', original)
                
                if level == 'h2':
                    pattern = f'^##\\s+{re.escape(original)}$'
                    replacement = f'## {optimized}'
                else:  # h3
                    pattern = f'^###\\s+{re.escape(original)}$'
                    replacement = f'### {optimized}'
                
                content = re.sub(pattern, replacement, content, count=1, flags=re.MULTILINE)
            
            return content
            
        except Exception as e:
            logger.error(f"Error applying title and headings: {e}")
            return content
    
    async def _generate_meta_description(
        self,
        content: str,
        primary_keyword: str,
        user_id: int
    ) -> str:
        """Generate SEO-optimized meta description."""
        try:
            self.llm_service.user_id = user_id
            
            content_preview = " ".join(content.split()[:200])
            
            prompt = f"""Create an SEO-optimized meta description.

Primary Keyword: {primary_keyword}
Content Preview: {content_preview}

Requirements:
1. 155-160 characters
2. Include primary keyword naturally
3. Compelling and click-worthy
4. Summarize the content value
5. Include a call-to-action if appropriate

Return ONLY the meta description, nothing else."""

            result = await self.llm_service.generate_content(
                prompt=prompt,
                options={"temperature": 0.7, "max_tokens": 100}
            )
            
            if result.get("success"):
                return result.get("content", "").strip().strip('"\'')
            
            return ""
            
        except Exception as e:
            logger.error(f"Meta description generation error: {e}")
            return ""
