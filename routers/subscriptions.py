"""
Subscription Routes - BYOK Pricing System
Handles subscription management with BYOK pricing
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
import logging
from utils.DbManager import DbManager
from utils.BYOKCalculator import BYOKCalculator
from routers.settings import verify_token

subscriptions_router = APIRouter()
logger = logging.getLogger(__name__)


class CreateSubscriptionRequest(BaseModel):
    plan_id: str
    billing_cycle: str = 'monthly'
    payment_method_id: Optional[str] = None


class UpgradeSubscriptionRequest(BaseModel):
    new_plan_id: str
    billing_cycle: Optional[str] = None


class CancelSubscriptionRequest(BaseModel):
    cancel_at_period_end: bool = True
    reason: Optional[str] = None


@subscriptions_router.get("/current")
async def get_current_subscription(user_id: int = Depends(verify_token)):
    """
    Get current user's subscription details with BYOK status.
    """
    try:
        db = DbManager()
        
        query = """
            SELECT 
                id, user_id, plan_id, status, billing_cycle,
                is_byok, byok_coverage, base_price, final_price, discount_amount,
                current_period_start, current_period_end, cancel_at_period_end,
                created_at, updated_at
            FROM user_subscriptions
            WHERE user_id = %s AND status IN ('active', 'trialing')
            ORDER BY created_at DESC
            LIMIT 1
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (user_id,))
                result = cursor.fetchone()
        
        if not result:
            # No active subscription - return free plan
            return {
                "subscription": {
                    "id": None,
                    "user_id": user_id,
                    "plan_id": "free",
                    "status": "active",
                    "billing_cycle": "monthly",
                    "is_byok": False,
                    "byok_coverage": 0,
                    "pricing": {
                        "base_price": 0,
                        "byok_price": 0,
                        "final_price": 0,
                        "discount": 0,
                        "savings_percentage": 0
                    }
                }
            }
        
        # Calculate pricing
        pricing = BYOKCalculator.calculate_pricing(
            result['plan_id'],
            result['billing_cycle'] or 'monthly',
            result['is_byok']
        )
        
        return {
            "subscription": {
                "id": result['id'],
                "user_id": result['user_id'],
                "plan_id": result['plan_id'],
                "status": result['status'],
                "billing_cycle": result['billing_cycle'],
                "is_byok": result['is_byok'],
                "byok_coverage": result['byok_coverage'],
                "pricing": pricing,
                "current_period_start": result['current_period_start'].isoformat() if result['current_period_start'] else None,
                "current_period_end": result['current_period_end'].isoformat() if result['current_period_end'] else None,
                "cancel_at_period_end": result['cancel_at_period_end'],
                "created_at": result['created_at'].isoformat() if result['created_at'] else None
            }
        }
    
    except Exception as e:
        logger.error(f"Get subscription error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get subscription")


@subscriptions_router.post("/create")
async def create_subscription(
    data: CreateSubscriptionRequest,
    user_id: int = Depends(verify_token)
):
    """
    Create a new subscription for a user.
    """
    try:
        db = DbManager()
        
        # Check if user already has active subscription
        check_query = """
            SELECT id FROM user_subscriptions
            WHERE user_id = %s AND status IN ('active', 'trialing')
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(check_query, (user_id,))
                existing = cursor.fetchone()
        
        if existing:
            raise HTTPException(
                status_code=400,
                detail="User already has an active subscription"
            )
        
        # Calculate BYOK status
        is_byok = BYOKCalculator.is_byok_eligible(user_id, data.plan_id)
        coverage, _, _ = BYOKCalculator.calculate_coverage(user_id, data.plan_id)
        pricing = BYOKCalculator.calculate_pricing(data.plan_id, data.billing_cycle, is_byok)
        
        # Create subscription
        insert_query = """
            INSERT INTO user_subscriptions
            (user_id, plan_id, status, billing_cycle, is_byok, byok_coverage,
             base_price, final_price, discount_amount, current_period_start, current_period_end)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW() + INTERVAL '1 month')
            RETURNING id
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(
                    insert_query,
                    (
                        user_id, data.plan_id, 'active', data.billing_cycle,
                        is_byok, coverage, pricing['base_price'],
                        pricing['final_price'], pricing['discount']
                    )
                )
                sub_id = cursor.fetchone()['id']
                conn.commit()
        
        logger.info(f"Created subscription {sub_id} for user {user_id}")
        
        return {
            "subscription": {
                "id": sub_id,
                "status": "active",
                "plan_id": data.plan_id,
                "is_byok": is_byok,
                "final_price": pricing['final_price']
            },
            "message": "Subscription created successfully"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Create subscription error: {e}")
        raise HTTPException(status_code=500, detail="Failed to create subscription")


@subscriptions_router.put("/upgrade")
async def upgrade_subscription(
    data: UpgradeSubscriptionRequest,
    user_id: int = Depends(verify_token)
):
    """
    Upgrade or change subscription plan.
    """
    try:
        db = DbManager()
        
        # Get current subscription
        query = """
            SELECT id, plan_id, billing_cycle
            FROM user_subscriptions
            WHERE user_id = %s AND status = 'active'
            ORDER BY created_at DESC
            LIMIT 1
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (user_id,))
                current_sub = cursor.fetchone()
        
        if not current_sub:
            raise HTTPException(status_code=404, detail="No active subscription found")
        
        # Calculate new BYOK status
        new_billing_cycle = data.billing_cycle or current_sub['billing_cycle']
        is_byok = BYOKCalculator.is_byok_eligible(user_id, data.new_plan_id)
        coverage, _, _ = BYOKCalculator.calculate_coverage(user_id, data.new_plan_id)
        pricing = BYOKCalculator.calculate_pricing(data.new_plan_id, new_billing_cycle, is_byok)
        
        # Update subscription
        update_query = """
            UPDATE user_subscriptions
            SET plan_id = %s, billing_cycle = %s, is_byok = %s, byok_coverage = %s,
                base_price = %s, final_price = %s, discount_amount = %s, updated_at = NOW()
            WHERE id = %s
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(
                    update_query,
                    (
                        data.new_plan_id, new_billing_cycle, is_byok, coverage,
                        pricing['base_price'], pricing['final_price'], pricing['discount'],
                        current_sub['id']
                    )
                )
                conn.commit()
        
        logger.info(f"Upgraded subscription {current_sub['id']} to {data.new_plan_id}")
        
        return {
            "subscription": {
                "id": current_sub['id'],
                "plan_id": data.new_plan_id,
                "billing_cycle": new_billing_cycle,
                "is_byok": is_byok,
                "final_price": pricing['final_price']
            },
            "message": "Subscription upgraded successfully"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Upgrade subscription error: {e}")
        raise HTTPException(status_code=500, detail="Failed to upgrade subscription")


@subscriptions_router.delete("/cancel")
async def cancel_subscription(
    data: CancelSubscriptionRequest,
    user_id: int = Depends(verify_token)
):
    """
    Cancel current subscription.
    """
    try:
        db = DbManager()
        
        # Get current subscription
        query = """
            SELECT id, plan_id, current_period_end
            FROM user_subscriptions
            WHERE user_id = %s AND status = 'active'
            ORDER BY created_at DESC
            LIMIT 1
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (user_id,))
                current_sub = cursor.fetchone()
        
        if not current_sub:
            raise HTTPException(status_code=404, detail="No active subscription found")
        
        if data.cancel_at_period_end:
            # Mark for cancellation at period end
            update_query = """
                UPDATE user_subscriptions
                SET cancel_at_period_end = TRUE, canceled_at = NOW(), updated_at = NOW()
                WHERE id = %s
            """
            status = "active"
            message = "Subscription will be canceled at period end"
        else:
            # Cancel immediately
            update_query = """
                UPDATE user_subscriptions
                SET status = 'canceled', cancel_at_period_end = FALSE,
                    canceled_at = NOW(), updated_at = NOW()
                WHERE id = %s
            """
            status = "canceled"
            message = "Subscription canceled immediately"
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(update_query, (current_sub['id'],))
                conn.commit()
        
        logger.info(f"Canceled subscription {current_sub['id']}")
        
        return {
            "subscription": {
                "id": current_sub['id'],
                "status": status,
                "cancel_at_period_end": data.cancel_at_period_end,
                "cancellation_date": current_sub['current_period_end'].isoformat() if current_sub['current_period_end'] else None
            },
            "message": message
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Cancel subscription error: {e}")
        raise HTTPException(status_code=500, detail="Failed to cancel subscription")
