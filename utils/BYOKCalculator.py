"""
BYOK Calculator - Calculate BYOK coverage and pricing
Binary discount model: 100% coverage = 80% off, <100% = 0% off
"""

import logging
from typing import Dict, List, Optional, Tuple
from utils.DbManager import DbManager

logger = logging.getLogger(__name__)


class BYOKCalculator:
    """
    Calculate BYOK (Bring Your Own Keys) coverage and pricing.
    Binary discount: 100% coverage = 80% discount, anything less = 0% discount
    """
    
    # Plan pricing (in paise/cents - multiply by 100)
    PLAN_PRICING = {
        'free': {
            'monthly': 0,
            'annual': 0
        },
        'starter': {
            'monthly': 149900,  # ₹1,499
            'annual': 1439040   # ₹14,390.40 (20% off)
        },
        'professional': {
            'monthly': 499900,  # ₹4,999
            'annual': 4799040   # ₹47,990.40 (20% off)
        },
        'enterprise': {
            'monthly': 999900,  # ₹9,999
            'annual': 9599040   # ₹95,990.40 (20% off)
        }
    }
    
    # BYOK discount percentage (applied when 100% coverage)
    BYOK_DISCOUNT_PERCENTAGE = 80
    
    # Required features per plan (at least ONE provider from each category)
    PLAN_REQUIREMENTS = {
        'free': {
            'llm': ['groq', 'openai', 'anthropic', 'deepseek', 'google'],
            'search': []
        },
        'starter': {
            'llm': ['groq', 'openai', 'anthropic', 'deepseek', 'google'],
            'search': ['brave', 'tavily', 'serper']
        },
        'professional': {
            'llm': ['groq', 'openai', 'anthropic', 'deepseek', 'google'],
            'search': ['brave', 'tavily', 'serper'],
            'image': ['stability', 'google_image', 'openai_image', 'replicate']
        },
        'enterprise': {
            'llm': ['groq', 'openai', 'anthropic', 'deepseek', 'google'],
            'search': ['brave', 'tavily', 'serper'],
            'image': ['stability', 'google_image', 'openai_image', 'replicate'],
            'video': ['stability_video', 'replicate_video']
        }
    }
    
    @staticmethod
    def get_configured_keys(user_id: int) -> Dict[str, bool]:
        """Get which API keys are configured for a user"""
        db = DbManager()
        
        query = """
            SELECT key_name, encrypted_key
            FROM user_api_keys
            WHERE user_id = %s AND status = 'active'
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (user_id,))
                results = cursor.fetchall()
        
        configured = {}
        for row in results:
            key_name = row['key_name']
            has_key = bool(row['encrypted_key'])
            configured[key_name] = has_key
        
        return configured
    
    @staticmethod
    def calculate_coverage(user_id: int, plan_id: str) -> Tuple[int, Dict[str, bool], List[str]]:
        """
        Calculate BYOK coverage percentage for a plan.
        Returns: (coverage_percentage, coverage_by_category, missing_keys)
        """
        if plan_id not in BYOKCalculator.PLAN_REQUIREMENTS:
            return 0, {}, []
        
        requirements = BYOKCalculator.PLAN_REQUIREMENTS[plan_id]
        configured_keys = BYOKCalculator.get_configured_keys(user_id)
        
        coverage_by_category = {}
        missing_categories = []
        
        # Check each required category
        for category, providers in requirements.items():
            if not providers:  # Empty list means not required
                coverage_by_category[category] = True
                continue
            
            # Check if user has AT LEAST ONE provider from this category
            has_provider = any(configured_keys.get(provider, False) for provider in providers)
            coverage_by_category[category] = has_provider
            
            if not has_provider:
                missing_categories.append(category)
        
        # Calculate coverage percentage
        total_categories = len([cat for cat, providers in requirements.items() if providers])
        covered_categories = sum(1 for covered in coverage_by_category.values() if covered)
        
        if total_categories == 0:
            coverage_percentage = 100
        else:
            coverage_percentage = int((covered_categories / total_categories) * 100)
        
        return coverage_percentage, coverage_by_category, missing_categories
    
    @staticmethod
    def is_byok_eligible(user_id: int, plan_id: str) -> bool:
        """Check if user is eligible for BYOK pricing (100% coverage)"""
        coverage, _, _ = BYOKCalculator.calculate_coverage(user_id, plan_id)
        return coverage == 100
    
    @staticmethod
    def calculate_pricing(plan_id: str, billing_cycle: str = 'monthly', is_byok: bool = False) -> Dict:
        """
        Calculate pricing for a plan with BYOK discount.
        Binary model: 100% coverage = 80% off, <100% = 0% off
        """
        if plan_id not in BYOKCalculator.PLAN_PRICING:
            raise ValueError(f"Invalid plan_id: {plan_id}")
        
        if billing_cycle not in ['monthly', 'annual']:
            raise ValueError(f"Invalid billing_cycle: {billing_cycle}")
        
        base_price = BYOKCalculator.PLAN_PRICING[plan_id][billing_cycle]
        
        if is_byok:
            # Apply 80% discount
            discount_amount = int(base_price * (BYOKCalculator.BYOK_DISCOUNT_PERCENTAGE / 100))
            final_price = base_price - discount_amount
            savings_percentage = BYOKCalculator.BYOK_DISCOUNT_PERCENTAGE
        else:
            # No discount
            discount_amount = 0
            final_price = base_price
            savings_percentage = 0
        
        return {
            'base_price': base_price,
            'byok_price': int(base_price * 0.2) if is_byok else base_price,  # 20% of base
            'final_price': final_price,
            'discount': discount_amount,
            'savings_percentage': savings_percentage
        }
    
    @staticmethod
    def get_byok_status(user_id: int, plan_id: str) -> Dict:
        """Get complete BYOK status for a user"""
        coverage, coverage_by_category, missing_categories = BYOKCalculator.calculate_coverage(user_id, plan_id)
        is_byok = coverage == 100
        configured_keys = BYOKCalculator.get_configured_keys(user_id)
        
        # Calculate potential savings
        pricing_without_byok = BYOKCalculator.calculate_pricing(plan_id, 'monthly', False)
        pricing_with_byok = BYOKCalculator.calculate_pricing(plan_id, 'monthly', True)
        
        monthly_savings = pricing_without_byok['final_price'] - pricing_with_byok['final_price']
        annual_savings = monthly_savings * 12
        
        return {
            'is_byok': is_byok,
            'is_hybrid': False,  # We don't support hybrid in binary model
            'is_managed': not is_byok,
            'coverage_percentage': coverage,
            'required_features': list(BYOKCalculator.PLAN_REQUIREMENTS[plan_id].keys()),
            'coverage': coverage_by_category,
            'configured_keys': configured_keys,
            'missing_categories': missing_categories,
            'potential_savings': {
                'monthly': monthly_savings,
                'annual': annual_savings
            }
        }
    
    @staticmethod
    def get_missing_keys_for_plan(user_id: int, plan_id: str) -> List[str]:
        """Get list of missing API key categories for a plan"""
        _, _, missing_categories = BYOKCalculator.calculate_coverage(user_id, plan_id)
        return missing_categories
