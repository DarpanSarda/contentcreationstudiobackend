"""
Workflow router for orchestrated content creation pipelines
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import logging
from agents.OrchestratorAgent import OrchestratorAgent
from utils.AuthUtils import AuthUtils
from utils.RedisManager import RedisManager

workflow_router = APIRouter()
security = HTTPBearer()
logger = logging.getLogger(__name__)

# Initialize services
orchestrator_agent = OrchestratorAgent()
redis_manager = RedisManager()


class WorkflowRequest(BaseModel):
    topic: str
    stages: Optional[List[str]] = None
    research_options: Optional[Dict[str, Any]] = None
    writing_options: Optional[Dict[str, Any]] = None
    image_options: Optional[Dict[str, Any]] = None
    publishing_options: Optional[Dict[str, Any]] = None


class RetryRequest(BaseModel):
    stages: Optional[List[str]] = None


def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Verify JWT token and return user_id"""
    token = credentials.credentials

    # Check if token is blacklisted
    if redis_manager.is_token_blacklisted(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked"
        )

    # Verify and decode token
    payload = AuthUtils.verify_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )

    return payload.get("user_id")


@workflow_router.post("/start")
async def start_workflow(
    data: WorkflowRequest,
    user_id: int = Depends(verify_token)
):
    """
    Start a new content creation workflow.

    Args:
        topic: Content topic
        stages: List of stages to execute (default: all)
        research_options: Research stage options
        writing_options: Writing stage options
        image_options: Image generation options
        publishing_options: Publishing options

    Returns:
        Workflow execution results
    """
    try:
        logger.info(f"Starting workflow for user {user_id}, topic: {data.topic}")

        # Build options dict
        options = {}
        if data.research_options:
            options["research_options"] = data.research_options
        if data.writing_options:
            options["writing_options"] = data.writing_options
        if data.image_options:
            options["image_options"] = data.image_options
        if data.publishing_options:
            options["publishing_options"] = data.publishing_options

        # Execute pipeline
        result = await orchestrator_agent.execute_pipeline(
            user_id=user_id,
            topic=data.topic,
            stages=data.stages,
            options=options
        )

        if not result.get("success"):
            error = result.get("error", "UNKNOWN_ERROR")
            message = result.get("message", "Workflow failed")

            # Handle cancelled workflows separately (not an error)
            if error == "WORKFLOW_CANCELLED":
                return {
                    "message": "Workflow was cancelled",
                    "workflow_id": result.get("workflow_id"),
                    "topic": result.get("topic"),
                    "completed_stages": result.get("completed_stages"),
                    "failed_stages": result.get("failed_stages"),
                    "status": "cancelled"
                }

            # Map errors to HTTP status codes
            status_code_map = {
                "PIPELINE_ERROR": 500,
                "RESEARCH_ERROR": 500,
                "WRITING_ERROR": 500,
                "IMAGE_ERROR": 500,
                "PUBLISHING_ERROR": 500
            }

            raise HTTPException(
                status_code=status_code_map.get(error, 500),
                detail=message
            )

        return {
            "message": "Workflow completed",
            "workflow_id": result.get("workflow_id"),
            "topic": result.get("topic"),
            "completed_stages": result.get("completed_stages"),
            "failed_stages": result.get("failed_stages"),
            "results": result.get("results"),
            "errors": result.get("errors"),
            "duration": result.get("duration"),
            "status": result.get("status")
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Workflow error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to start workflow"
        )


@workflow_router.get("/{workflow_id}")
async def get_workflow_status(
    workflow_id: str,
    user_id: int = Depends(verify_token)
):
    """
    Get status of a workflow.

    Args:
        workflow_id: Workflow ID

    Returns:
        Workflow status and results
    """
    try:
        result = await orchestrator_agent.get_workflow_status(workflow_id, user_id)

        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("message", "Workflow not found")
            )

        return {
            "workflow": result.get("workflow")
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get workflow status error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get workflow status"
        )


@workflow_router.get("/")
async def get_workflow_history(
    workflow_status: Optional[str] = None,
    limit: int = 20,
    user_id: int = Depends(verify_token)
):
    """
    Get workflow history for user.

    Args:
        workflow_status: Filter by status (optional)
        limit: Max results to return

    Returns:
        List of workflows
    """
    try:
        result = await orchestrator_agent.list_workflows(
            user_id=user_id,
            status=workflow_status,
            limit=limit
        )

        if not result.get("success"):
            raise HTTPException(
                status_code=500,
                detail=result.get("message", "Failed to get workflow history")
            )

        return {
            "workflows": result.get("workflows"),
            "total": result.get("total")
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get workflow history error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve workflow history"
        )


@workflow_router.post("/{workflow_id}/retry")
async def retry_workflow(
    workflow_id: str,
    data: RetryRequest,
    user_id: int = Depends(verify_token)
):
    """
    Retry a failed workflow or specific stages.

    Args:
        workflow_id: Workflow ID to retry
        stages: Specific stages to retry (default: failed stages)

    Returns:
        Retry results
    """
    try:
        logger.info(f"Retrying workflow {workflow_id} for user {user_id}")

        result = await orchestrator_agent.retry_workflow(
            workflow_id=workflow_id,
            user_id=user_id,
            stages=data.stages
        )

        if not result.get("success"):
            error = result.get("error", "UNKNOWN_ERROR")
            message = result.get("message", "Retry failed")

            status_code_map = {
                "NOT_FOUND": 404,
                "NO_FAILED_STAGES": 400,
                "RETRY_ERROR": 500
            }

            raise HTTPException(
                status_code=status_code_map.get(error, 500),
                detail=message
            )

        return {
            "message": "Retry completed",
            "workflow_id": result.get("workflow_id"),
            "completed_stages": result.get("completed_stages"),
            "failed_stages": result.get("failed_stages"),
            "results": result.get("results")
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Retry workflow error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to retry workflow"
        )


@workflow_router.delete("/{workflow_id}/cancel")
async def cancel_workflow(
    workflow_id: str,
    user_id: int = Depends(verify_token)
):
    """
    Cancel a running workflow.

    Sets a cancellation flag in Redis that the workflow will check
    between stages.

    Args:
        workflow_id: Workflow ID to cancel

    Returns:
        Cancellation status
    """
    try:
        # First verify the workflow exists and belongs to user
        result = await orchestrator_agent.get_workflow_status(workflow_id, user_id)

        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("message", "Workflow not found")
            )

        workflow = result.get("workflow")

        # Check if workflow is still running
        if workflow.get("status") not in ["running"]:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot cancel workflow with status: {workflow.get('status')}"
            )

        # Set cancellation flag in Redis
        cancellation_key = f"workflow:cancel:{workflow_id}"
        redis_manager.set_value(cancellation_key, "true", expiry=3600)  # 1 hour TTL

        logger.info(f"Cancellation requested for workflow {workflow_id}")

        return {
            "message": "Workflow cancellation requested",
            "workflow_id": workflow_id,
            "note": "The workflow will stop after completing the current stage"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Cancel workflow error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to cancel workflow"
        )