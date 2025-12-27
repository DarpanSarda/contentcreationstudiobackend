"""
Enhanced Billing Routes - Invoices and Payment Methods
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from typing import Optional
from datetime import datetime, timedelta
import logging
from utils.DbManager import DbManager
from utils.BYOKCalculator import BYOKCalculator
from routers.settings import verify_token

# Get existing billing router or create new one
try:
    from routers.billing import billing_router
except:
    billing_router = APIRouter()

logger = logging.getLogger(__name__)


class PaymentMethodRequest(BaseModel):
    payment_method_id: str
    set_as_default: bool = True
    card_last4: Optional[str] = None
    card_brand: Optional[str] = None
    exp_month: Optional[int] = None
    exp_year: Optional[int] = None


@billing_router.get("/invoices")
async def get_invoices(
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user_id: int = Depends(verify_token)
):
    """
    Get payment history and invoices.
    Returns paginated list of invoices with BYOK pricing breakdown.
    """
    try:
        db = DbManager()
        
        # Get invoices
        query = """
            SELECT 
                id, invoice_number, amount, status, is_byok,
                breakdown, pdf_url, paid_at, created_at
            FROM invoices
            WHERE user_id = %s
            ORDER BY created_at DESC
            LIMIT %s OFFSET %s
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (user_id, limit, offset))
                results = cursor.fetchall()
                
                # Get total count
                cursor.execute("SELECT COUNT(*) FROM invoices WHERE user_id = %s", (user_id,))
                total = cursor.fetchone()['count']
        
        invoices = []
        for row in results:
            invoices.append({
                "id": row['id'],
                "invoice_number": row['invoice_number'],
                "date": row['created_at'].isoformat() if row['created_at'] else None,
                "amount": row['amount'],
                "status": row['status'],
                "is_byok": row['is_byok'],
                "breakdown": row['breakdown'] or {},
                "pdf_url": row['pdf_url'],
                "paid_at": row['paid_at'].isoformat() if row['paid_at'] else None
            })
        
        return {
            "invoices": invoices,
            "total": total,
            "has_more": (offset + limit) < total
        }
    
    except Exception as e:
        logger.error(f"Get invoices error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get invoices")


@billing_router.get("/upcoming")
async def get_upcoming_invoice(user_id: int = Depends(verify_token)):
    """
    Get upcoming invoice preview.
    Shows what the next charge will be based on current subscription and BYOK status.
    """
    try:
        db = DbManager()
        
        # Get current subscription
        query = """
            SELECT 
                id, plan_id, billing_cycle, is_byok, final_price,
                base_price, discount_amount, current_period_end
            FROM user_subscriptions
            WHERE user_id = %s AND status = 'active'
            ORDER BY created_at DESC
            LIMIT 1
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (user_id,))
                subscription = cursor.fetchone()
        
        if not subscription:
            return {
                "upcoming_invoice": None,
                "message": "No active subscription"
            }
        
        # Calculate next billing date
        next_billing_date = subscription['current_period_end']
        if not next_billing_date:
            next_billing_date = datetime.now() + timedelta(days=30)
        
        # Build breakdown
        breakdown = {
            "base_price": subscription['base_price'],
            "byok_discount": -subscription['discount_amount'] if subscription['is_byok'] else 0,
            "total": subscription['final_price']
        }
        
        # Build items
        period_start = next_billing_date
        if subscription['billing_cycle'] == 'annual':
            period_end = period_start + timedelta(days=365)
        else:
            period_end = period_start + timedelta(days=30)
        
        plan_name = subscription['plan_id'].capitalize()
        byok_suffix = " - BYOK" if subscription['is_byok'] else ""
        
        items = [{
            "description": f"{plan_name} Plan{byok_suffix}",
            "amount": subscription['final_price'],
            "period": f"{period_start.strftime('%Y-%m-%d')} to {period_end.strftime('%Y-%m-%d')}"
        }]
        
        return {
            "upcoming_invoice": {
                "amount": subscription['final_price'],
                "date": next_billing_date.isoformat(),
                "is_byok": subscription['is_byok'],
                "breakdown": breakdown,
                "items": items
            }
        }
    
    except Exception as e:
        logger.error(f"Get upcoming invoice error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get upcoming invoice")


@billing_router.post("/payment-method")
async def update_payment_method(
    data: PaymentMethodRequest,
    user_id: int = Depends(verify_token)
):
    """
    Add or update payment method.
    In production, this would integrate with Stripe/Razorpay.
    """
    try:
        # This is a placeholder - in production you would:
        # 1. Validate payment method with payment provider
        # 2. Store payment method ID
        # 3. Set as default if requested
        
        # For now, just return success
        logger.info(f"Payment method updated for user {user_id}: {data.payment_method_id}")
        
        return {
            "payment_method": {
                "id": data.payment_method_id,
                "type": "card",
                "last4": data.card_last4 or "4242",
                "brand": data.card_brand or "visa",
                "exp_month": data.exp_month or 12,
                "exp_year": data.exp_year or 2025,
                "is_default": data.set_as_default
            },
            "message": "Payment method updated successfully"
        }
    
    except Exception as e:
        logger.error(f"Update payment method error: {e}")
        raise HTTPException(status_code=500, detail="Failed to update payment method")


@billing_router.post("/create-invoice")
async def create_invoice(
    user_id: int,
    amount: int,
    is_byok: bool = False,
    breakdown: dict = None
):
    """
    Create an invoice (internal endpoint).
    Used by billing system to generate invoices.
    """
    try:
        db = DbManager()
        
        # Generate invoice number
        invoice_number = f"INV-{datetime.now().strftime('%Y%m%d')}-{user_id}"
        
        # Get subscription
        sub_query = """
            SELECT id FROM user_subscriptions
            WHERE user_id = %s AND status = 'active'
            ORDER BY created_at DESC
            LIMIT 1
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(sub_query, (user_id,))
                sub = cursor.fetchone()
        
        sub_id = sub['id'] if sub else None
        
        # Create invoice
        insert_query = """
            INSERT INTO invoices
            (user_id, subscription_id, invoice_number, amount, status, is_byok, breakdown)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING id
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(
                    insert_query,
                    (user_id, sub_id, invoice_number, amount, 'pending', is_byok, breakdown or {})
                )
                invoice_id = cursor.fetchone()['id']
                conn.commit()
        
        logger.info(f"Created invoice {invoice_id} for user {user_id}")
        
        return {
            "invoice_id": invoice_id,
            "invoice_number": invoice_number,
            "amount": amount
        }
    
    except Exception as e:
        logger.error(f"Create invoice error: {e}")
        raise HTTPException(status_code=500, detail="Failed to create invoice")
