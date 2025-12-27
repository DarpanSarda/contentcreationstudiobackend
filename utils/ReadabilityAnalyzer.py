"""
Readability Analyzer - Calculate readability scores and metrics
"""

import logging
import re
from typing import Dict, Any
import math

logger = logging.getLogger(__name__)


class ReadabilityAnalyzer:
    """
    Analyze content readability using various metrics.
    Provides Flesch Reading Ease, Flesch-Kincaid Grade Level, and recommendations.
    """
    
    @staticmethod
    def calculate_readability(content: str) -> Dict[str, Any]:
        """
        Calculate comprehensive readability metrics.
        
        Args:
            content: Content to analyze
            
        Returns:
            Dict with readability scores and recommendations
        """
        try:
            # Clean content
            text = re.sub(r'[#*`\[\]]', '', content)  # Remove markdown
            text = re.sub(r'\n+', ' ', text)  # Remove newlines
            text = text.strip()
            
            if not text:
                return {
                    "success": False,
                    "error": "Empty content"
                }
            
            # Count sentences
            sentences = re.split(r'[.!?]+', text)
            sentences = [s.strip() for s in sentences if s.strip()]
            sentence_count = len(sentences)
            
            if sentence_count == 0:
                sentence_count = 1
            
            # Count words
            words = text.split()
            word_count = len(words)
            
            if word_count == 0:
                return {
                    "success": False,
                    "error": "No words found"
                }
            
            # Count syllables
            syllable_count = ReadabilityAnalyzer._count_syllables(text)
            
            # Calculate metrics
            avg_sentence_length = word_count / sentence_count
            avg_syllables_per_word = syllable_count / word_count
            
            # Flesch Reading Ease (0-100, higher is easier)
            flesch_reading_ease = 206.835 - (1.015 * avg_sentence_length) - (84.6 * avg_syllables_per_word)
            flesch_reading_ease = max(0, min(100, flesch_reading_ease))  # Clamp to 0-100
            
            # Flesch-Kincaid Grade Level
            flesch_kincaid_grade = (0.39 * avg_sentence_length) + (11.8 * avg_syllables_per_word) - 15.59
            flesch_kincaid_grade = max(0, flesch_kincaid_grade)
            
            # Determine rating
            rating = ReadabilityAnalyzer._get_rating(flesch_reading_ease)
            
            # Generate recommendations
            recommendations = ReadabilityAnalyzer._generate_recommendations(
                flesch_reading_ease,
                avg_sentence_length,
                avg_syllables_per_word
            )
            
            return {
                "success": True,
                "scores": {
                    "flesch_reading_ease": round(flesch_reading_ease, 1),
                    "flesch_kincaid_grade": round(flesch_kincaid_grade, 1),
                    "rating": rating
                },
                "metrics": {
                    "word_count": word_count,
                    "sentence_count": sentence_count,
                    "syllable_count": syllable_count,
                    "avg_sentence_length": round(avg_sentence_length, 1),
                    "avg_syllables_per_word": round(avg_syllables_per_word, 2)
                },
                "recommendations": recommendations
            }
            
        except Exception as e:
            logger.error(f"Readability calculation error: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    @staticmethod
    def _count_syllables(text: str) -> int:
        """
        Count syllables in text (approximate).
        
        Args:
            text: Text to analyze
            
        Returns:
            Syllable count
        """
        text = text.lower()
        text = re.sub(r'[^a-z\s]', '', text)
        words = text.split()
        
        syllable_count = 0
        
        for word in words:
            if not word:
                continue
            
            # Count vowel groups
            vowels = 'aeiouy'
            word_syllables = 0
            previous_was_vowel = False
            
            for char in word:
                is_vowel = char in vowels
                if is_vowel and not previous_was_vowel:
                    word_syllables += 1
                previous_was_vowel = is_vowel
            
            # Adjust for silent e
            if word.endswith('e'):
                word_syllables -= 1
            
            # Ensure at least 1 syllable per word
            if word_syllables == 0:
                word_syllables = 1
            
            syllable_count += word_syllables
        
        return syllable_count
    
    @staticmethod
    def _get_rating(flesch_score: float) -> str:
        """
        Get readability rating from Flesch score.
        
        Args:
            flesch_score: Flesch Reading Ease score
            
        Returns:
            Rating string
        """
        if flesch_score >= 90:
            return "Very Easy"
        elif flesch_score >= 80:
            return "Easy"
        elif flesch_score >= 70:
            return "Fairly Easy"
        elif flesch_score >= 60:
            return "Standard"
        elif flesch_score >= 50:
            return "Fairly Difficult"
        elif flesch_score >= 30:
            return "Difficult"
        else:
            return "Very Difficult"
    
    @staticmethod
    def _generate_recommendations(
        flesch_score: float,
        avg_sentence_length: float,
        avg_syllables: float
    ) -> list:
        """
        Generate readability improvement recommendations.
        
        Args:
            flesch_score: Flesch Reading Ease score
            avg_sentence_length: Average sentence length
            avg_syllables: Average syllables per word
            
        Returns:
            List of recommendations
        """
        recommendations = []
        
        # Check sentence length
        if avg_sentence_length > 25:
            recommendations.append("Shorten sentences (current avg: {:.1f} words, target: 15-20)".format(avg_sentence_length))
        elif avg_sentence_length > 20:
            recommendations.append("Consider breaking up some longer sentences")
        
        # Check word complexity
        if avg_syllables > 1.7:
            recommendations.append("Use simpler words (current avg: {:.2f} syllables/word, target: <1.6)".format(avg_syllables))
        
        # Overall readability
        if flesch_score < 60:
            recommendations.append("Overall readability is below standard - simplify language and structure")
        elif flesch_score < 70:
            recommendations.append("Good readability, minor improvements possible")
        else:
            recommendations.append("Excellent readability!")
        
        # Add positive feedback
        if flesch_score >= 70 and avg_sentence_length <= 20:
            recommendations.append("✓ Well-structured content with good flow")
        
        return recommendations
