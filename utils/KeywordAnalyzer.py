"""
Keyword Analyzer - Analyze keyword density and distribution
"""

import logging
import re
from typing import Dict, Any, List
from collections import Counter

logger = logging.getLogger(__name__)


class KeywordAnalyzer:
    """
    Analyze keyword usage, density, and distribution in content.
    """
    
    @staticmethod
    def analyze_keywords(
        content: str,
        keywords: List[str],
        target_density: float = 2.0
    ) -> Dict[str, Any]:
        """
        Analyze keyword density and distribution.
        
        Args:
            content: Content to analyze
            keywords: List of keywords to track
            target_density: Target keyword density percentage (default: 2.0%)
            
        Returns:
            Dict with keyword analysis
        """
        try:
            # Clean content
            text = re.sub(r'[#*`\[\]]', '', content)  # Remove markdown
            text = re.sub(r'\n+', ' ', text)
            text = text.lower()
            
            # Count total words
            words = text.split()
            total_words = len(words)
            
            if total_words == 0:
                return {
                    "success": False,
                    "error": "No words found in content"
                }
            
            # Analyze each keyword
            keyword_data = []
            
            for keyword in keywords:
                keyword_lower = keyword.lower()
                
                # Count occurrences
                count = text.count(keyword_lower)
                
                # Calculate density
                density = (count / total_words) * 100
                
                # Determine if optimal (1-3% is generally good)
                is_optimal = 1.0 <= density <= 3.0
                
                # Determine status
                if density < 1.0:
                    status = "underused"
                    recommendation = f"Increase usage (current: {density:.2f}%, target: 1-3%)"
                elif density > 3.0:
                    status = "overused"
                    recommendation = f"Reduce usage to avoid keyword stuffing (current: {density:.2f}%, target: 1-3%)"
                else:
                    status = "optimal"
                    recommendation = f"Good keyword density ({density:.2f}%)"
                
                keyword_data.append({
                    "keyword": keyword,
                    "count": count,
                    "density": round(density, 2),
                    "is_optimal": is_optimal,
                    "status": status,
                    "recommendation": recommendation
                })
            
            # Sort by density (descending)
            keyword_data.sort(key=lambda x: x["density"], reverse=True)
            
            # Identify primary keyword (highest density)
            primary_keyword = keyword_data[0] if keyword_data else None
            
            # Generate overall recommendations
            recommendations = KeywordAnalyzer._generate_recommendations(keyword_data)
            
            return {
                "success": True,
                "total_words": total_words,
                "primary_keyword": primary_keyword,
                "keywords": keyword_data,
                "recommendations": recommendations
            }
            
        except Exception as e:
            logger.error(f"Keyword analysis error: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    @staticmethod
    def extract_top_phrases(content: str, n: int = 10) -> List[Dict[str, Any]]:
        """
        Extract top N-grams (2-3 word phrases) from content.
        
        Args:
            content: Content to analyze
            n: Number of top phrases to return
            
        Returns:
            List of top phrases with counts
        """
        try:
            # Clean content
            text = re.sub(r'[#*`\[\]]', '', content)
            text = re.sub(r'\n+', ' ', text)
            text = text.lower()
            
            # Remove common words
            stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 
                         'of', 'with', 'by', 'from', 'as', 'is', 'was', 'are', 'were', 'be', 
                         'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will',
                         'would', 'should', 'could', 'may', 'might', 'must', 'can', 'this',
                         'that', 'these', 'those', 'it', 'its', 'they', 'them', 'their'}
            
            words = [w for w in text.split() if w not in stop_words and len(w) > 2]
            
            # Extract 2-grams and 3-grams
            bigrams = [' '.join(words[i:i+2]) for i in range(len(words)-1)]
            trigrams = [' '.join(words[i:i+3]) for i in range(len(words)-2)]
            
            # Count occurrences
            bigram_counts = Counter(bigrams)
            trigram_counts = Counter(trigrams)
            
            # Get top phrases
            top_bigrams = bigram_counts.most_common(n//2)
            top_trigrams = trigram_counts.most_common(n//2)
            
            # Combine and format
            top_phrases = []
            for phrase, count in top_bigrams + top_trigrams:
                if count > 1:  # Only include phrases that appear more than once
                    top_phrases.append({
                        "phrase": phrase,
                        "count": count,
                        "type": "bigram" if len(phrase.split()) == 2 else "trigram"
                    })
            
            # Sort by count
            top_phrases.sort(key=lambda x: x["count"], reverse=True)
            
            return top_phrases[:n]
            
        except Exception as e:
            logger.error(f"Phrase extraction error: {e}")
            return []
    
    @staticmethod
    def _generate_recommendations(keyword_data: List[Dict]) -> List[str]:
        """
        Generate keyword optimization recommendations.
        
        Args:
            keyword_data: Keyword analysis data
            
        Returns:
            List of recommendations
        """
        recommendations = []
        
        # Count statuses
        underused = sum(1 for k in keyword_data if k["status"] == "underused")
        overused = sum(1 for k in keyword_data if k["status"] == "overused")
        optimal = sum(1 for k in keyword_data if k["status"] == "optimal")
        
        if optimal == len(keyword_data):
            recommendations.append("✓ All keywords have optimal density!")
        else:
            if underused > 0:
                recommendations.append(f"{underused} keyword(s) are underused - increase usage naturally")
            if overused > 0:
                recommendations.append(f"{overused} keyword(s) are overused - reduce to avoid keyword stuffing")
        
        # Primary keyword check
        if keyword_data:
            primary = keyword_data[0]
            if primary["density"] < 1.0:
                recommendations.append(f"Primary keyword '{primary['keyword']}' needs more prominence")
            elif primary["density"] > 3.0:
                recommendations.append(f"Primary keyword '{primary['keyword']}' may be over-optimized")
        
        # Distribution recommendation
        recommendations.append("Distribute keywords naturally throughout content (intro, body, conclusion)")
        
        return recommendations
