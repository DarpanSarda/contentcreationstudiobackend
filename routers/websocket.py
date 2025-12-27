"""
WebSocket Router - Real-time updates via WebSocket
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query
from fastapi.security import HTTPBearer
import logging
import asyncio
from utils.WebSocketManager import websocket_manager
from utils.AuthUtils import AuthUtils
from services.AgentStatusService import AgentStatusService
from services.ContentService import ContentService

router = APIRouter(prefix="/ws", tags=["WebSocket"])
logger = logging.getLogger(__name__)

# Export manager for use in other modules
manager = websocket_manager


async def verify_websocket_token(token: str) -> int:
    """Verify JWT token for WebSocket connection"""
    try:
        payload = AuthUtils.verify_token(token)
        if not payload:
            raise Exception("Invalid token")
        return payload.get("user_id")
    except Exception as e:
        logger.error(f"WebSocket auth error: {e}")
        raise


@router.websocket("/agent/status")
async def agent_status_websocket(
    websocket: WebSocket,
    token: str = Query(...)
):
    """
    WebSocket endpoint for real-time agent status updates.
    
    Query Parameters:
    - token: JWT authentication token
    
    Sends updates every 2 seconds with current agent status.
    """
    try:
        # Verify token
        user_id = await verify_websocket_token(token)
        
        # Connect
        await websocket_manager.connect(websocket, user_id)
        logger.info(f"Agent status WebSocket connected for user {user_id}")
        
        agent_service = AgentStatusService()
        
        try:
            while True:
                # Get current agent status
                status = agent_service.get_agent_status(user_id)
                
                # Send to client
                await websocket.send_json({
                    "type": "agent_status",
                    "data": status,
                    "timestamp": asyncio.get_event_loop().time()
                })
                
                # Wait 2 seconds before next update
                await asyncio.sleep(2)
        
        except WebSocketDisconnect:
            logger.info(f"Agent status WebSocket disconnected for user {user_id}")
        except Exception as e:
            logger.error(f"Error in agent status WebSocket: {e}")
        finally:
            websocket_manager.disconnect(websocket, user_id)
    
    except Exception as e:
        logger.error(f"WebSocket connection error: {e}")
        await websocket.close(code=1008, reason="Authentication failed")


@router.websocket("/workflow/{workflow_id}")
async def workflow_progress_websocket(
    websocket: WebSocket,
    workflow_id: str,
    token: str = Query(...)
):
    """
    WebSocket endpoint for real-time workflow progress updates.
    
    Path Parameters:
    - workflow_id: Workflow ID to monitor
    
    Query Parameters:
    - token: JWT authentication token
    
    Receives real-time updates as workflow progresses through stages.
    """
    try:
        # Verify token
        user_id = await verify_websocket_token(token)
        
        # Connect to workflow updates
        await websocket_manager.connect_workflow(websocket, workflow_id)
        logger.info(f"Workflow WebSocket connected for workflow {workflow_id}")
        
        # Send initial connection confirmation
        await websocket.send_json({
            "type": "connected",
            "workflow_id": workflow_id,
            "message": "Connected to workflow updates"
        })
        
        try:
            # Keep connection alive and wait for updates
            # Updates will be sent from OrchestratorAgent via websocket_manager
            while True:
                # Wait for messages from client (ping/pong)
                data = await websocket.receive_text()
                
                # Echo back for keep-alive
                if data == "ping":
                    await websocket.send_json({"type": "pong"})
        
        except WebSocketDisconnect:
            logger.info(f"Workflow WebSocket disconnected for workflow {workflow_id}")
        except Exception as e:
            logger.error(f"Error in workflow WebSocket: {e}")
        finally:
            websocket_manager.disconnect_workflow(websocket, workflow_id)
    
    except Exception as e:
        logger.error(f"WebSocket connection error: {e}")
        await websocket.close(code=1008, reason="Authentication failed")


@router.websocket("/notifications")
async def notifications_websocket(
    websocket: WebSocket,
    token: str = Query(...)
):
    """
    WebSocket endpoint for real-time notifications.
    
    Query Parameters:
    - token: JWT authentication token
    
    Receives notifications about workflow completions, errors, etc.
    """
    try:
        # Verify token
        user_id = await verify_websocket_token(token)
        
        # Connect
        await websocket_manager.connect(websocket, user_id)
        logger.info(f"Notifications WebSocket connected for user {user_id}")
        
        # Send connection confirmation
        await websocket.send_json({
            "type": "connected",
            "message": "Connected to notifications"
        })
        
        try:
            # Keep connection alive
            while True:
                # Wait for ping from client
                data = await websocket.receive_text()
                
                if data == "ping":
                    await websocket.send_json({"type": "pong"})
        
        except WebSocketDisconnect:
            logger.info(f"Notifications WebSocket disconnected for user {user_id}")
        except Exception as e:
            logger.error(f"Error in notifications WebSocket: {e}")
        finally:
            websocket_manager.disconnect(websocket, user_id)
    
    except Exception as e:
        logger.error(f"WebSocket connection error: {e}")
        await websocket.close(code=1008, reason="Authentication failed")
