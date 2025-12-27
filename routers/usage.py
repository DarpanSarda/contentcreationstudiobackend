"""
Usage Tracking Routes - Track API usage and content generation
"""

from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime, timedelta
import logging
from utils.DbManager import DbManager
from routers.settings import verify_token

usage_router = APIRouter()
logger = logging.getLogger(__name__)


@usage_router.get("/current")
async def get_current_usage(user_id: int = Depends(verify_token)):
    """
    Get current billing period usage.
    Shows API calls and content pieces used in current period.
    """
    try:
        db = DbManager()
        
        # Get current subscription to determine billing period
        sub_query = """
            SELECT 
                id, plan_id, current_period_start, current_period_end
            FROM user_subscriptions
            WHERE user_id = %s AND status IN ('active', 'trialing')
            ORDER BY created_at DESC
            LIMIT 1
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(sub_query, (user_id,))
                subscription = cursor.fetchone()
        
        if not subscription:
            # No subscription - use current month
            period_start = datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            period_end = (period_start + timedelta(days=32)).replace(day=1) - timedelta(seconds=1)
            plan_id = 'free'
        else:
            period_start = subscription['current_period_start']
            period_end = subscription['current_period_end']
            plan_id = subscription['plan_id']
        
        # Get or create usage tracking record
        usage_query = """
            SELECT 
                api_calls, content_pieces_used
            FROM usage_tracking
            WHERE user_id = %s 
            AND period_start = %s 
            AND period_end = %s
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(usage_query, (user_id, period_start, period_end))
                usage = cursor.fetchone()
        
        if not usage:
            # Create default usage record
            api_calls = {
                'llm': {'total': 0, 'byok': 0, 'managed': 0},
                'search': {'total': 0, 'byok': 0, 'managed': 0},
                'image': {'total': 0, 'byok': 0, 'managed': 0},
                'video': {'total': 0, 'byok': 0, 'managed': 0}
            }
            content_pieces_used = 0
        else:
            api_calls = usage['api_calls'] or {
                'llm': {'total': 0, 'byok': 0, 'managed': 0},
                'search': {'total': 0, 'byok': 0, 'managed': 0},
                'image': {'total': 0, 'byok': 0, 'managed': 0},
                'video': {'total': 0, 'byok': 0, 'managed': 0}
            }
            content_pieces_used = usage['content_pieces_used'] or 0
        
        # Get plan limits
        plan_limits = {
            'free': {'content_pieces': 5},
            'starter': {'content_pieces': 50},
            'professional': {'content_pieces': 200},
            'enterprise': {'content_pieces': 1000}
        }
        
        limit = plan_limits.get(plan_id, {}).get('content_pieces', 0)
        
        # Get subscription pricing
        if subscription:
            sub_pricing_query = """
                SELECT final_price FROM user_subscriptions WHERE id = %s
            """
            with db.get_connection() as conn:
                with db.get_cursor(connection=conn) as cursor:
                    cursor.execute(sub_pricing_query, (subscription['id'],))
                    pricing_result = cursor.fetchone()
            
            subscription_cost = pricing_result['final_price'] if pricing_result else 0
        else:
            subscription_cost = 0
        
        return {
            "period": {
                "start": period_start.isoformat() if period_start else None,
                "end": period_end.isoformat() if period_end else None
            },
            "usage": {
                "content_pieces": {
                    "used": content_pieces_used,
                    "limit": limit,
                    "percentage": int((content_pieces_used / limit * 100)) if limit > 0 else 0
                },
                "api_calls": api_calls
            },
            "estimated_cost": {
                "subscription": subscription_cost,
                "api_usage": 0,  # BYOK means no API costs
                "total": subscription_cost
            }
        }
    
    except Exception as e:
        logger.error(f"Get usage error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get usage")


@usage_router.post("/track")
async def track_usage(
    content_pieces: int = 0,
    api_calls: dict = None,
    user_id: int = Depends(verify_token)
):
    """
    Track usage (internal endpoint for system use).
    Updates usage tracking for current billing period.
    """
    try:
        db = DbManager()
        
        # Get current subscription period
        sub_query = """
            SELECT current_period_start, current_period_end, id
            FROM user_subscriptions
            WHERE user_id = %s AND status IN ('active', 'trialing')
            ORDER BY created_at DESC
            LIMIT 1
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(sub_query, (user_id,))
                subscription = cursor.fetchone()
        
        if not subscription:
            period_start = datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            period_end = (period_start + timedelta(days=32)).replace(day=1) - timedelta(seconds=1)
            sub_id = None
        else:
            period_start = subscription['current_period_start']
            period_end = subscription['current_period_end']
            sub_id = subscription['id']
        
        # Upsert usage tracking
        upsert_query = """
            INSERT INTO usage_tracking
            (user_id, subscription_id, period_start, period_end, api_calls, content_pieces_used)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (user_id, period_start, period_end)
            DO UPDATE SET
                content_pieces_used = usage_tracking.content_pieces_used + EXCLUDED.content_pieces_used,
                api_calls = EXCLUDED.api_calls,
                updated_at = NOW()
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(
                    upsert_query,
                    (user_id, sub_id, period_start, period_end, api_calls or {}, content_pieces)
                )
                conn.commit()
        
        return {"success": True, "message": "Usage tracked"}
    
    except Exception as e:
        logger.error(f"Track usage error: {e}")
        raise HTTPException(status_code=500, detail="Failed to track usage")
