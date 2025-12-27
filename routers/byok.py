"""
BYOK Routes - BYOK Status and Pricing Calculation
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
import logging
from utils.BYOKCalculator import BYOKCalculator
from routers.settings import verify_token

byok_router = APIRouter()
logger = logging.getLogger(__name__)


class CalculatePricingRequest(BaseModel):
    plan_id: str
    billing_cycle: str = 'monthly'


@byok_router.get("/status")
async def get_byok_status(user_id: int = Depends(verify_token)):
    """
    Get user's BYOK eligibility and coverage.
    Shows which API keys are configured and potential savings.
    """
    try:
        # Get current subscription to determine plan
        from utils.DbManager import DbManager
        db = DbManager()
        
        query = """
            SELECT plan_id FROM user_subscriptions
            WHERE user_id = %s AND status IN ('active', 'trialing')
            ORDER BY created_at DESC
            LIMIT 1
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (user_id,))
                result = cursor.fetchone()
        
        plan_id = result['plan_id'] if result else 'starter'
        
        # Get BYOK status
        status = BYOKCalculator.get_byok_status(user_id, plan_id)
        
        return status
    
    except Exception as e:
        logger.error(f"Get BYOK status error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get BYOK status")


@byok_router.post("/calculate")
async def calculate_byok_pricing(
    data: CalculatePricingRequest,
    user_id: int = Depends(verify_token)
):
    """
    Calculate BYOK pricing for a specific plan.
    Shows what the price would be with current API key configuration.
    """
    try:
        # Check BYOK eligibility
        is_byok_eligible = BYOKCalculator.is_byok_eligible(user_id, data.plan_id)
        coverage, coverage_by_category, missing = BYOKCalculator.calculate_coverage(user_id, data.plan_id)
        
        # Calculate pricing
        pricing = BYOKCalculator.calculate_pricing(
            data.plan_id,
            data.billing_cycle,
            is_byok_eligible
        )
        
        # Get monthly and annual prices for comparison
        monthly_pricing = BYOKCalculator.calculate_pricing(data.plan_id, 'monthly', is_byok_eligible)
        annual_pricing = BYOKCalculator.calculate_pricing(data.plan_id, 'annual', is_byok_eligible)
        
        message = "You qualify for BYOK pricing!" if is_byok_eligible else "Add missing API keys to qualify for BYOK pricing"
        
        return {
            "plan_id": data.plan_id,
            "billing_cycle": data.billing_cycle,
            "is_byok_eligible": is_byok_eligible,
            "coverage_percentage": coverage,
            "coverage_by_category": coverage_by_category,
            "missing_categories": missing,
            "pricing": {
                "base_price_monthly": BYOKCalculator.PLAN_PRICING[data.plan_id]['monthly'],
                "base_price_annual": BYOKCalculator.PLAN_PRICING[data.plan_id]['annual'],
                "byok_price_monthly": monthly_pricing['final_price'],
                "byok_price_annual": annual_pricing['final_price'],
                "final_price": pricing['final_price'],
                "discount": pricing['discount'],
                "savings_percentage": pricing['savings_percentage']
            },
            "message": message
        }
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Calculate BYOK pricing error: {e}")
        raise HTTPException(status_code=500, detail="Failed to calculate pricing")
