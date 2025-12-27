"""
Billing Service - Handles user billing, subscriptions, and usage tracking
"""

from typing import Dict, Any, Optional
from datetime import datetime, timedelta
from decimal import Decimal
import logging
from utils.DbManager import DbManager

logger = logging.getLogger(__name__)


class BillingService:
    """Service for managing user billing and subscriptions"""
    
    def __init__(self):
        self.db = DbManager()
    
    def get_billing_info(self, user_id: int) -> Dict[str, Any]:
        """
        Get user's billing information.
        
        Args:
            user_id: User ID
            
        Returns:
            Dictionary with billing details
        """
        try:
            query = """
                SELECT 
                    plan_name,
                    monthly_quota,
                    billing_cycle_start,
                    billing_cycle_end,
                    payment_method,
                    billing_email,
                    status
                FROM user_subscriptions
                WHERE user_id = %s AND status = 'active'
                ORDER BY created_at DESC
                LIMIT 1
            """
            
            result = self.db.execute_query(query, (user_id,), dict_cursor=True)
            
            if result and len(result) > 0:
                row = result[0]
                return {
                    "current_plan": row.get('plan_name', 'Free'),
                    "monthly_quota": row.get('monthly_quota', 10000),
                    "next_billing_date": row.get('billing_cycle_end').isoformat() if row.get('billing_cycle_end') else None,
                    "payment_method": row.get('payment_method', 'No payment method'),
                    "billing_email": row.get('billing_email', ''),
                    "status": row.get('status', 'active')
                }
            else:
                # Return default free plan
                return {
                    "current_plan": "Free",
                    "monthly_quota": 10000,
                    "next_billing_date": None,
                    "payment_method": "No payment method",
                    "billing_email": "",
                    "status": "active"
                }
        
        except Exception as e:
            logger.error(f"Error getting billing info: {e}")
            # Return default values on error
            return {
                "current_plan": "Free",
                "monthly_quota": 10000,
                "next_billing_date": None,
                "payment_method": "No payment method",
                "billing_email": "",
                "status": "active"
            }
    
    def get_usage(self, user_id: int) -> Dict[str, Any]:
        """
        Get user's current usage statistics.
        
        Calculates usage based on:
        - Workflows completed
        - Content pieces created
        - Publishing actions
        - NOT AI costs (users provide their own keys)
        
        Args:
            user_id: User ID
            
        Returns:
            Dictionary with usage details
        """
        try:
            # Get billing info for quota
            billing_info = self.get_billing_info(user_id)
            monthly_quota = billing_info.get('monthly_quota', 10000)
            
            # Calculate usage from actual platform usage (workflows + content + publishing)
            query = """
                WITH workflow_count AS (
                    SELECT COUNT(*) as workflows
                    FROM workflows
                    WHERE user_id = %s
                      AND created_at >= NOW() - INTERVAL '30 days'
                ),
                content_count AS (
                    SELECT COUNT(*) as content_pieces
                    FROM content
                    WHERE user_id = %s
                      AND created_at >= NOW() - INTERVAL '30 days'
                ),
                publishing_count AS (
                    SELECT COUNT(*) as publications
                    FROM publishing_history
                    WHERE user_id = %s
                      AND created_at >= NOW() - INTERVAL '30 days'
                )
                SELECT 
                    COALESCE(w.workflows, 0) as workflows,
                    COALESCE(c.content_pieces, 0) as content_pieces,
                    COALESCE(p.publications, 0) as publications
                FROM workflow_count w
                CROSS JOIN content_count c
                CROSS JOIN publishing_count p
            """
            
            result = self.db.execute_query(
                query, 
                (user_id, user_id, user_id), 
                dict_cursor=True
            )
            
            if result and len(result) > 0:
                row = result[0]
                workflows = row.get('workflows', 0) or 0
                content_pieces = row.get('content_pieces', 0) or 0
                publications = row.get('publications', 0) or 0
                
                # Calculate total usage (each action counts as 1 unit)
                # Workflows are weighted more (count as 5 units each)
                # Content creation counts as 2 units
                # Publishing counts as 1 unit
                used = (workflows * 5) + (content_pieces * 2) + publications
            else:
                used = 0
                workflows = 0
                content_pieces = 0
                publications = 0
            
            # Calculate percentage
            percentage = (used / monthly_quota * 100) if monthly_quota > 0 else 0
            
            # Send billing notifications based on usage
            try:
                import asyncio
                from utils.NotificationHelper import send_billing_notification
                
                # Check if we should send notifications
                if percentage >= 100:
                    # Quota exceeded
                    asyncio.create_task(send_billing_notification(
                        user_id=user_id,
                        message=f"You've exceeded your monthly quota of {monthly_quota} units. Upgrade your plan to continue.",
                        alert_type="critical"
                    ))
                elif percentage >= 80:
                    # 80% warning
                    asyncio.create_task(send_billing_notification(
                        user_id=user_id,
                        message=f"You've used {int(percentage)}% of your monthly quota ({used}/{monthly_quota} units).",
                        alert_type="warning"
                    ))
            except Exception as e:
                logger.error(f"Failed to send billing notification: {e}")
            
            # Calculate reset date (first day of next month)
            today = datetime.now()
            if today.month == 12:
                reset_date = datetime(today.year + 1, 1, 1)
            else:
                reset_date = datetime(today.year, today.month + 1, 1)
            
            return {
                "used": used,
                "limit": monthly_quota,
                "percentage": round(percentage, 1),
                "reset_date": reset_date.isoformat(),
                "breakdown": {
                    "workflows": workflows,
                    "content_pieces": content_pieces,
                    "publications": publications
                },
                "ai_cost": 0.0  # Users provide their own API keys
            }
        
        except Exception as e:
            logger.error(f"Error getting usage: {e}")
            return {
                "used": 0,
                "limit": 10000,
                "percentage": 0.0,
                "reset_date": datetime.now().isoformat(),
                "breakdown": {
                    "workflows": 0,
                    "content_pieces": 0,
                    "publications": 0
                },
                "ai_cost": 0.0
            }
    
    def update_payment_method(
        self,
        user_id: int,
        payment_method_id: str,
        card_last4: str,
        card_brand: str
    ) -> Dict[str, Any]:
        """
        Update user's payment method.
        
        Args:
            user_id: User ID
            payment_method_id: Payment method ID from payment processor
            card_last4: Last 4 digits of card
            card_brand: Card brand (visa, mastercard, etc.)
            
        Returns:
            Success status and message
        """
        try:
            # Format payment method display string
            payment_method = f"{card_brand.capitalize()} ending in {card_last4}"
            
            # Update in database
            query = """
                UPDATE user_subscriptions
                SET payment_method = %s,
                    payment_method_id = %s,
                    updated_at = NOW()
                WHERE user_id = %s AND status = 'active'
            """
            
            self.db.execute_update(
                query,
                (payment_method, payment_method_id, user_id)
            )
            
            logger.info(f"Updated payment method for user {user_id}")
            
            return {
                "success": True,
                "message": "Payment method updated successfully"
            }
        
        except Exception as e:
            logger.error(f"Error updating payment method: {e}")
            return {
                "success": False,
                "message": f"Failed to update payment method: {str(e)}"
            }
    
    def upgrade_plan(
        self,
        user_id: int,
        plan_name: str,
        monthly_quota: int
    ) -> Dict[str, Any]:
        """
        Upgrade user's subscription plan.
        
        Args:
            user_id: User ID
            plan_name: New plan name
            monthly_quota: New monthly quota
            
        Returns:
            Success status and message
        """
        try:
            # Calculate billing cycle
            today = datetime.now()
            cycle_start = today
            cycle_end = today + timedelta(days=30)
            
            # Update or insert subscription
            query = """
                INSERT INTO user_subscriptions 
                (user_id, plan_name, monthly_quota, billing_cycle_start, billing_cycle_end, status)
                VALUES (%s, %s, %s, %s, %s, 'active')
                ON CONFLICT (user_id) 
                DO UPDATE SET 
                    plan_name = EXCLUDED.plan_name,
                    monthly_quota = EXCLUDED.monthly_quota,
                    billing_cycle_start = EXCLUDED.billing_cycle_start,
                    billing_cycle_end = EXCLUDED.billing_cycle_end,
                    updated_at = NOW()
            """
            
            self.db.execute_update(
                query,
                (user_id, plan_name, monthly_quota, cycle_start, cycle_end)
            )
            
            logger.info(f"Upgraded plan for user {user_id} to {plan_name}")
            
            return {
                "success": True,
                "message": f"Successfully upgraded to {plan_name} plan"
            }
        
        except Exception as e:
            logger.error(f"Error upgrading plan: {e}")
            return {
                "success": False,
                "message": f"Failed to upgrade plan: {str(e)}"
            }
