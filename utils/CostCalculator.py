"""
Cost Calculator - Utility for calculating API costs for AI operations
"""

from typing import Dict, Optional
import logging

logger = logging.getLogger(__name__)


class CostCalculator:
    """Calculate costs for various AI operations"""
    
    # Pricing per 1M tokens (as of 2024)
    PRICING = {
        # OpenAI GPT-4
        "gpt-4-turbo": {
            "input": 10.00,   # $10 per 1M input tokens
            "output": 30.00    # $30 per 1M output tokens
        },
        "gpt-4": {
            "input": 30.00,
            "output": 60.00
        },
        # OpenAI GPT-3.5
        "gpt-3.5-turbo": {
            "input": 0.50,
            "output": 1.50
        },
        # Claude
        "claude-3-opus": {
            "input": 15.00,
            "output": 75.00
        },
        "claude-3-sonnet": {
            "input": 3.00,
            "output": 15.00
        },
        "claude-3-haiku": {
            "input": 0.25,
            "output": 1.25
        },
        # Gemini
        "gemini-pro": {
            "input": 0.50,
            "output": 1.50
        },
        "gemini-1.5-pro": {
            "input": 3.50,
            "output": 10.50
        },
        # Groq (Llama models) - Very cheap!
        "llama-3.1-405b": {
            "input": 0.00,    # Free tier or very low cost
            "output": 0.00
        },
        "llama-3.1-70b": {
            "input": 0.00,
            "output": 0.00
        },
        "llama-3.1-8b": {
            "input": 0.00,
            "output": 0.00
        },
        "llama-3-70b": {
            "input": 0.00,
            "output": 0.00
        },
        "llama-3-8b": {
            "input": 0.00,
            "output": 0.00
        },
        # Generic Groq pricing (if specific model not found)
        "groq": {
            "input": 0.00,
            "output": 0.00
        },
        # Image generation (per image)
        "dall-e-3": 0.040,      # $0.04 per image (1024x1024)
        "dall-e-2": 0.020,      # $0.02 per image (1024x1024)
        "stable-diffusion": 0.002  # $0.002 per image
    }
    
    @staticmethod
    def calculate_llm_cost(
        model: str,
        input_tokens: int,
        output_tokens: int
    ) -> float:
        """
        Calculate cost for LLM API call.
        
        Args:
            model: Model name (e.g., 'gpt-4-turbo', 'claude-3-sonnet')
            input_tokens: Number of input tokens
            output_tokens: Number of output tokens
            
        Returns:
            Cost in USD
        """
        try:
            if model not in CostCalculator.PRICING:
                logger.warning(f"Unknown model {model}, using gpt-3.5-turbo pricing")
                model = "gpt-3.5-turbo"
            
            pricing = CostCalculator.PRICING[model]
            
            # Calculate cost (pricing is per 1M tokens)
            input_cost = (input_tokens / 1_000_000) * pricing["input"]
            output_cost = (output_tokens / 1_000_000) * pricing["output"]
            
            total_cost = input_cost + output_cost
            
            return round(total_cost, 4)
            
        except Exception as e:
            logger.error(f"Error calculating LLM cost: {e}")
            return 0.0
    
    @staticmethod
    def calculate_image_cost(
        model: str,
        num_images: int = 1
    ) -> float:
        """
        Calculate cost for image generation.
        
        Args:
            model: Model name (e.g., 'dall-e-3', 'stable-diffusion')
            num_images: Number of images generated
            
        Returns:
            Cost in USD
        """
        try:
            if model not in CostCalculator.PRICING:
                logger.warning(f"Unknown image model {model}, using stable-diffusion pricing")
                model = "stable-diffusion"
            
            cost_per_image = CostCalculator.PRICING[model]
            total_cost = cost_per_image * num_images
            
            return round(total_cost, 4)
            
        except Exception as e:
            logger.error(f"Error calculating image cost: {e}")
            return 0.0
    
    @staticmethod
    def estimate_research_cost(
        num_queries: int = 5,
        model: str = "gpt-3.5-turbo"
    ) -> float:
        """
        Estimate cost for research stage.
        
        Args:
            num_queries: Number of search queries generated
            model: LLM model used
            
        Returns:
            Estimated cost in USD
        """
        # Estimate: ~500 input tokens, ~200 output tokens per query generation
        # Plus summarization: ~2000 input, ~500 output
        query_cost = CostCalculator.calculate_llm_cost(model, 500, 200)
        summary_cost = CostCalculator.calculate_llm_cost(model, 2000, 500)
        
        return round(query_cost + summary_cost, 4)
    
    @staticmethod
    def estimate_writing_cost(
        content_length: str = "medium",
        model: str = "gpt-4-turbo"
    ) -> float:
        """
        Estimate cost for writing stage.
        
        Args:
            content_length: Length of content (short/medium/long)
            model: LLM model used
            
        Returns:
            Estimated cost in USD
        """
        # Token estimates based on content length
        estimates = {
            "short": (1000, 500),      # ~500 words
            "medium": (2000, 1500),    # ~1000 words
            "long": (3000, 3000)       # ~2000 words
        }
        
        input_tokens, output_tokens = estimates.get(content_length, estimates["medium"])
        
        return CostCalculator.calculate_llm_cost(model, input_tokens, output_tokens)


# Example usage:
if __name__ == "__main__":
    # Calculate cost for a GPT-4 Turbo call
    cost = CostCalculator.calculate_llm_cost("gpt-4-turbo", 1000, 500)
    print(f"GPT-4 Turbo cost: ${cost}")
    
    # Calculate cost for image generation
    image_cost = CostCalculator.calculate_image_cost("dall-e-3", 1)
    print(f"DALL-E 3 cost: ${image_cost}")
    
    # Estimate research stage cost
    research_cost = CostCalculator.estimate_research_cost()
    print(f"Research stage cost: ${research_cost}")
    
    # Estimate writing stage cost
    writing_cost = CostCalculator.estimate_writing_cost("medium", "gpt-4-turbo")
    print(f"Writing stage cost: ${writing_cost}")
