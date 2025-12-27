"""
Support router - Support ticket management
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from typing import Optional
import logging
from utils.DbManager import DbManager
from utils.AuthUtils import AuthUtils
from utils.RedisManager import RedisManager

support_router = APIRouter()
security = HTTPBearer()
logger = logging.getLogger(__name__)

redis_manager = RedisManager()


class SupportTicketRequest(BaseModel):
    subject: str
    description: str
    priority: Optional[str] = "medium"
    category: Optional[str] = "general"


class UpdateTicketRequest(BaseModel):
    status: Optional[str] = None
    priority: Optional[str] = None


def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Verify JWT token and return user_id"""
    token = credentials.credentials

    if redis_manager.is_token_blacklisted(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked"
        )

    payload = AuthUtils.verify_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )

    return payload.get("user_id")


@support_router.post("/ticket")
async def create_support_ticket(
    data: SupportTicketRequest,
    user_id: int = Depends(verify_token)
):
    """
    Create support ticket

    Creates a new support ticket and returns the ticket ID
    """
    try:
        print("data", data)
        db = DbManager()

        valid_priorities = ["low", "medium", "high", "urgent"]
        if data.priority not in valid_priorities:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid priority. Must be one of: {', '.join(valid_priorities)}"
            )

        valid_categories = [
            "general",
            "platform_connection",
            "technical_issue",
            "feature_request",
            "billing",
            "other"
        ]
        if data.category not in valid_categories:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid category. Must be one of: {', '.join(valid_categories)}"
            )

        insert_query = """
            INSERT INTO support_tickets
            (user_id, subject, description, priority, category, status)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id, created_at
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(
                    insert_query,
                    (
                        user_id,
                        data.subject,
                        data.description,
                        data.priority,
                        data.category,
                        "open"
                    )
                )
                result = cursor.fetchone()
                conn.commit()

        ticket_id = result.get("id")
        created_at = result.get("created_at")

        logger.info(f"Support ticket {ticket_id} created by user {user_id}")

        return {
            "success": True,
            "ticket_id": ticket_id,
            "message": "Ticket created successfully",
            "created_at": created_at
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Create support ticket error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to create support ticket"
        )


@support_router.get("/tickets")
async def get_support_tickets(
    status_filter: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
    user_id: int = Depends(verify_token)
):
    """
    Get user's support tickets

    Returns all support tickets for the authenticated user with optional filtering
    """
    try:
        db = DbManager()

        if status_filter:
            query = """
                SELECT id, subject, description, priority, category, status,
                       created_at, updated_at, resolved_at
                FROM support_tickets
                WHERE user_id = %s AND status = %s
                ORDER BY created_at DESC
                LIMIT %s OFFSET %s
            """
            params = (user_id, status_filter, limit, offset)
        else:
            query = """
                SELECT id, subject, description, priority, category, status,
                       created_at, updated_at, resolved_at
                FROM support_tickets
                WHERE user_id = %s
                ORDER BY created_at DESC
                LIMIT %s OFFSET %s
            """
            params = (user_id, limit, offset)

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, params)
                results = cursor.fetchall()

        tickets = []
        for row in results:
            tickets.append({
                "id": row.get("id"),
                "subject": row.get("subject"),
                "description": row.get("description"),
                "priority": row.get("priority"),
                "category": row.get("category"),
                "status": row.get("status"),
                "created_at": str(row.get("created_at", "")),
                "updated_at": str(row.get("updated_at", "")),
                "resolved_at": str(row.get("resolved_at", "")) if row.get("resolved_at") else None
            })

        return {
            "success": True,
            "tickets": tickets,
            "total": len(tickets)
        }

    except Exception as e:
        logger.error(f"Get support tickets error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get support tickets"
        )


@support_router.get("/tickets/{ticket_id}")
async def get_ticket_details(
    ticket_id: int,
    user_id: int = Depends(verify_token)
):
    """
    Get detailed information about a specific ticket

    Returns full ticket details including all fields
    """
    try:
        db = DbManager()

        query = """
            SELECT id, subject, description, priority, category, status,
                   created_at, updated_at, resolved_at, response
            FROM support_tickets
            WHERE id = %s AND user_id = %s
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (ticket_id, user_id))
                result = cursor.fetchone()

        if not result:
            raise HTTPException(
                status_code=404,
                detail="Ticket not found"
            )

        ticket = {
            "id": result.get("id"),
            "subject": result.get("subject"),
            "description": result.get("description"),
            "priority": result.get("priority"),
            "category": result.get("category"),
            "status": result.get("status"),
            "response": result.get("response"),
            "created_at": str(result.get("created_at", "")),
            "updated_at": str(result.get("updated_at", "")),
            "resolved_at": str(result.get("resolved_at", "")) if result.get("resolved_at") else None
        }

        return {
            "success": True,
            "ticket": ticket
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get ticket details error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get ticket details"
        )


@support_router.put("/tickets/{ticket_id}")
async def update_ticket(
    ticket_id: int,
    data: UpdateTicketRequest,
    user_id: int = Depends(verify_token)
):
    """
    Update a support ticket

    Allows updating status and priority of a ticket
    """
    try:
        db = DbManager()

        check_query = """
            SELECT id, status FROM support_tickets
            WHERE id = %s AND user_id = %s
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(check_query, (ticket_id, user_id))
                existing = cursor.fetchone()

        if not existing:
            raise HTTPException(
                status_code=404,
                detail="Ticket not found"
            )

        updates = []
        params = []

        if data.status:
            valid_statuses = ["open", "in_progress", "resolved", "closed"]
            if data.status not in valid_statuses:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid status. Must be one of: {', '.join(valid_statuses)}"
                )
            updates.append("status = %s")
            params.append(data.status)

            if data.status in ["resolved", "closed"]:
                updates.append("resolved_at = NOW()")

        if data.priority:
            valid_priorities = ["low", "medium", "high", "urgent"]
            if data.priority not in valid_priorities:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid priority. Must be one of: {', '.join(valid_priorities)}"
                )
            updates.append("priority = %s")
            params.append(data.priority)

        if not updates:
            raise HTTPException(
                status_code=400,
                detail="No updates provided"
            )

        updates.append("updated_at = NOW()")
        params.extend([ticket_id, user_id])

        update_query = f"""
            UPDATE support_tickets
            SET {', '.join(updates)}
            WHERE id = %s AND user_id = %s
            RETURNING id, status, priority, updated_at
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(update_query, tuple(params))
                result = cursor.fetchone()
                conn.commit()

        logger.info(f"Ticket {ticket_id} updated by user {user_id}")

        return {
            "success": True,
            "message": "Ticket updated successfully",
            "ticket_id": result.get("id"),
            "status": result.get("status"),
            "priority": result.get("priority"),
            "updated_at": str(result.get("updated_at", ""))
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Update ticket error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to update ticket"
        )


@support_router.delete("/tickets/{ticket_id}")
async def delete_ticket(
    ticket_id: int,
    user_id: int = Depends(verify_token)
):
    """
    Delete a support ticket

    Permanently deletes a support ticket
    """
    try:
        db = DbManager()

        check_query = """
            SELECT id FROM support_tickets
            WHERE id = %s AND user_id = %s
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(check_query, (ticket_id, user_id))
                existing = cursor.fetchone()

        if not existing:
            raise HTTPException(
                status_code=404,
                detail="Ticket not found"
            )

        delete_query = """
            DELETE FROM support_tickets
            WHERE id = %s AND user_id = %s
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(delete_query, (ticket_id, user_id))
                conn.commit()

        logger.info(f"Ticket {ticket_id} deleted by user {user_id}")

        return {
            "success": True,
            "message": "Ticket deleted successfully",
            "ticket_id": ticket_id
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Delete ticket error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to delete ticket"
        )
