"""
WebSocket Connection Manager for real-time updates
"""

from typing import Dict, List, Set
from fastapi import WebSocket
import logging
import asyncio
import json

logger = logging.getLogger(__name__)


class WebSocketManager:
    """Manages WebSocket connections for real-time updates"""
    
    def __init__(self):
        # Store active connections: {user_id: [websocket1, websocket2, ...]}
        self.active_connections: Dict[int, List[WebSocket]] = {}
        
        # Store workflow-specific connections: {workflow_id: [websocket1, ...]}
        self.workflow_connections: Dict[str, List[WebSocket]] = {}
    
    async def connect(self, websocket: WebSocket, user_id: int):
        """
        Accept and store a new WebSocket connection.
        
        Args:
            websocket: WebSocket connection
            user_id: User ID
        """
        await websocket.accept()
        
        if user_id not in self.active_connections:
            self.active_connections[user_id] = []
        
        self.active_connections[user_id].append(websocket)
        logger.info(f"WebSocket connected for user {user_id}. Total connections: {len(self.active_connections[user_id])}")
    
    def disconnect(self, websocket: WebSocket, user_id: int):
        """
        Remove a WebSocket connection.
        
        Args:
            websocket: WebSocket connection
            user_id: User ID
        """
        if user_id in self.active_connections:
            if websocket in self.active_connections[user_id]:
                self.active_connections[user_id].remove(websocket)
                logger.info(f"WebSocket disconnected for user {user_id}")
            
            # Clean up empty lists
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]
    
    async def connect_workflow(self, websocket: WebSocket, workflow_id: str):
        """
        Connect to a specific workflow for updates.
        
        Args:
            websocket: WebSocket connection
            workflow_id: Workflow ID
        """
        await websocket.accept()
        
        if workflow_id not in self.workflow_connections:
            self.workflow_connections[workflow_id] = []
        
        self.workflow_connections[workflow_id].append(websocket)
        logger.info(f"WebSocket connected for workflow {workflow_id}")
    
    def disconnect_workflow(self, websocket: WebSocket, workflow_id: str):
        """
        Disconnect from workflow updates.
        
        Args:
            websocket: WebSocket connection
            workflow_id: Workflow ID
        """
        if workflow_id in self.workflow_connections:
            if websocket in self.workflow_connections[workflow_id]:
                self.workflow_connections[workflow_id].remove(websocket)
                logger.info(f"WebSocket disconnected from workflow {workflow_id}")
            
            # Clean up empty lists
            if not self.workflow_connections[workflow_id]:
                del self.workflow_connections[workflow_id]
    
    async def broadcast_to_user(self, user_id: int, message: dict):
        """
        Broadcast a message to all connections for a specific user.
        
        Args:
            user_id: User ID
            message: Message dictionary to send
        """
        if user_id not in self.active_connections:
            return
        
        # Get list of connections to avoid modification during iteration
        connections = self.active_connections[user_id].copy()
        
        for websocket in connections:
            try:
                await websocket.send_json(message)
            except Exception as e:
                logger.error(f"Error sending message to user {user_id}: {e}")
                # Remove dead connection
                self.disconnect(websocket, user_id)
    
    async def broadcast_to_workflow(self, workflow_id: str, message: dict):
        """
        Broadcast a message to all connections watching a workflow.
        
        Args:
            workflow_id: Workflow ID
            message: Message dictionary to send
        """
        if workflow_id not in self.workflow_connections:
            return
        
        # Get list of connections to avoid modification during iteration
        connections = self.workflow_connections[workflow_id].copy()
        
        for websocket in connections:
            try:
                await websocket.send_json(message)
            except Exception as e:
                logger.error(f"Error sending message to workflow {workflow_id}: {e}")
                # Remove dead connection
                self.disconnect_workflow(websocket, workflow_id)
    
    async def send_notification(self, user_id: int, notification: dict) -> bool:
        """
        Send notification to all active connections for a user.
        
        Args:
            user_id: User ID
            notification: Notification data dictionary
            
        Returns:
            bool: True if sent to at least one connection, False otherwise
        """
        if user_id not in self.active_connections:
            logger.info(f"No active connections for user {user_id}")
            return False
        
        message = {
            "type": "notification",
            "data": notification
        }
        
        await self.broadcast_to_user(user_id, message)
        return True
    
    def get_connection_count(self, user_id: int) -> int:
        """Get number of active connections for a user"""
        return len(self.active_connections.get(user_id, []))
    
    def get_total_connections(self) -> int:
        """Get total number of active connections"""
        return sum(len(conns) for conns in self.active_connections.values())


# Global instance
websocket_manager = WebSocketManager()
