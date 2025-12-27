"""
Agent Status Service - Handles agent status, metrics, and monitoring
"""

from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import logging
from utils.DbManager import DbManager

logger = logging.getLogger(__name__)


class AgentStatusService:
    """Service for managing agent status and performance metrics"""

    def __init__(self):
        self.db = DbManager()

    def get_agent_status(self, user_id: int) -> Dict[str, Any]:
        """
        Get real-time status of all agents for a user.
        
        Args:
            user_id: User ID
            
        Returns:
            Dictionary with agent status information
        """
        try:
            agents = []
            agent_names = [
                {"id": "research", "name": "Research Agent"},
                {"id": "writing", "name": "Writing Agent"},
                {"id": "image", "name": "Image Generation Agent"},
                {"id": "publishing", "name": "Publishing Agent"}
            ]

            for agent_info in agent_names:
                agent_id = agent_info["id"]
                agent_name = agent_info["name"]

                # Get current task from running workflows
                current_task = self._get_current_task(user_id, agent_id)
                
                # Get queue length (workflows waiting for this stage)
                queue_length = self._get_queue_length(user_id, agent_id)
                
                # Get last activity timestamp
                last_activity = self._get_last_activity(user_id, agent_id)
                
                # Get error message if any
                error_message = self._get_latest_error(user_id, agent_id)
                
                # Determine status
                status = self._determine_status(current_task, error_message)
                
                # Get performance metrics
                performance = self._get_performance_metrics(user_id, agent_id)

                agents.append({
                    "id": agent_id,
                    "name": agent_name,
                    "status": status,
                    "current_task": current_task,
                    "queue_length": queue_length,
                    "last_activity": last_activity,
                    "error_message": error_message,
                    "performance": performance
                })

            return {"agents": agents}

        except Exception as e:
            logger.error(f"Error getting agent status: {e}")
            raise

    def _get_current_task(self, user_id: int, agent_id: str) -> Optional[str]:
        """Get the current task for an agent"""
        try:
            # Map agent_id to workflow stage
            stage_map = {
                "research": "research",
                "writing": "writing",
                "image": "image",
                "publishing": "publishing"
            }
            stage = stage_map.get(agent_id)

            query = """
                SELECT topic
                FROM workflows
                WHERE user_id = %s 
                  AND current_stage = %s 
                  AND status = 'running'
                ORDER BY updated_at DESC
                LIMIT 1
            """
            result = self.db.execute_query(query, (user_id, stage), dict_cursor=True)
            
            if result and len(result) > 0:
                return result[0].get('topic')
            return None

        except Exception as e:
            logger.error(f"Error getting current task: {e}")
            return None

    def _get_queue_length(self, user_id: int, agent_id: str) -> int:
        """Get number of workflows waiting for this agent"""
        try:
            stage_map = {
                "research": "research",
                "writing": "writing",
                "image": "image",
                "publishing": "publishing"
            }
            stage = stage_map.get(agent_id)

            # Count workflows that need this stage but haven't completed it
            query = """
                SELECT COUNT(*) as count
                FROM workflows
                WHERE user_id = %s 
                  AND status IN ('pending', 'running')
                  AND stages::jsonb ? %s
                  AND NOT (completed_stages::jsonb ? %s)
            """
            result = self.db.execute_query(query, (user_id, stage, stage), dict_cursor=True)
            
            if result and len(result) > 0:
                return result[0].get('count', 0)
            return 0

        except Exception as e:
            logger.error(f"Error getting queue length: {e}")
            return 0

    def _get_last_activity(self, user_id: int, agent_id: str) -> Optional[str]:
        """Get timestamp of last activity for an agent"""
        try:
            # Check agent_logs table first
            query = """
                SELECT created_at
                FROM agent_logs
                WHERE user_id = %s AND agent_name = %s
                ORDER BY created_at DESC
                LIMIT 1
            """
            result = self.db.execute_query(query, (user_id, agent_id), dict_cursor=True)
            
            if result and len(result) > 0:
                timestamp = result[0].get('created_at')
                if timestamp:
                    return timestamp.isoformat() + 'Z'

            # Fallback to content table
            content_type_map = {
                "research": "research",
                "writing": ["article", "blog", "social"],
                "image": "image",
                "publishing": None  # Check workflows instead
            }
            
            content_type = content_type_map.get(agent_id)
            
            if content_type:
                if isinstance(content_type, list):
                    query = """
                        SELECT created_at
                        FROM content
                        WHERE user_id = %s AND content_type = ANY(%s)
                        ORDER BY created_at DESC
                        LIMIT 1
                    """
                    result = self.db.execute_query(query, (user_id, content_type), dict_cursor=True)
                else:
                    query = """
                        SELECT created_at
                        FROM content
                        WHERE user_id = %s AND content_type = %s
                        ORDER BY created_at DESC
                        LIMIT 1
                    """
                    result = self.db.execute_query(query, (user_id, content_type), dict_cursor=True)
                
                if result and len(result) > 0:
                    timestamp = result[0].get('created_at')
                    if timestamp:
                        return timestamp.isoformat() + 'Z'

            return None

        except Exception as e:
            logger.error(f"Error getting last activity: {e}")
            return None

    def _get_latest_error(self, user_id: int, agent_id: str) -> Optional[str]:
        """Get the latest error message for an agent"""
        try:
            # Check agent_logs for recent errors
            query = """
                SELECT message
                FROM agent_logs
                WHERE user_id = %s 
                  AND agent_name = %s 
                  AND level = 'error'
                  AND created_at > NOW() - INTERVAL '1 hour'
                ORDER BY created_at DESC
                LIMIT 1
            """
            result = self.db.execute_query(query, (user_id, agent_id), dict_cursor=True)
            
            if result and len(result) > 0:
                return result[0].get('message')

            # Check workflow errors
            stage_map = {
                "research": "research",
                "writing": "writing",
                "image": "image",
                "publishing": "publishing"
            }
            stage = stage_map.get(agent_id)

            query = """
                SELECT errors
                FROM workflows
                WHERE user_id = %s 
                  AND failed_stages::jsonb ? %s
                  AND updated_at > NOW() - INTERVAL '1 hour'
                ORDER BY updated_at DESC
                LIMIT 1
            """
            result = self.db.execute_query(query, (user_id, stage), dict_cursor=True)
            
            if result and len(result) > 0:
                errors = result[0].get('errors', {})
                if isinstance(errors, dict) and stage in errors:
                    return errors[stage]

            return None

        except Exception as e:
            logger.error(f"Error getting latest error: {e}")
            return None

    def _determine_status(self, current_task: Optional[str], error_message: Optional[str]) -> str:
        """Determine agent status based on current task and errors"""
        if error_message:
            return "error"
        elif current_task:
            return "running"
        else:
            return "idle"

    def _get_performance_metrics(self, user_id: int, agent_id: str) -> Dict[str, float]:
        """Get performance metrics for an agent"""
        try:
            # Try to get from agent_metrics table first
            query = """
                SELECT metric_type, value
                FROM agent_metrics
                WHERE user_id = %s 
                  AND agent_id = %s
                  AND created_at > NOW() - INTERVAL '24 hours'
                ORDER BY created_at DESC
            """
            result = self.db.execute_query(query, (user_id, agent_id), dict_cursor=True)
            
            if result and len(result) > 0:
                metrics = {}
                for row in result:
                    metric_type = row.get('metric_type')
                    value = float(row.get('value', 0))
                    
                    # Get the latest value for each metric type
                    if metric_type not in metrics:
                        if metric_type == 'success_rate':
                            metrics['success_rate'] = value
                        elif metric_type == 'error_rate':
                            metrics['error_rate'] = value
                        elif metric_type == 'avg_completion_time':
                            metrics['avg_completion_time'] = value
                
                # Fill in missing metrics with calculated values
                calculated = self._calculate_metrics_from_workflows(user_id, agent_id)
                return {
                    "success_rate": metrics.get('success_rate', calculated['success_rate']),
                    "error_rate": metrics.get('error_rate', calculated['error_rate']),
                    "avg_completion_time": metrics.get('avg_completion_time', calculated['avg_completion_time'])
                }

            # Fallback: Calculate from workflows
            return self._calculate_metrics_from_workflows(user_id, agent_id)

        except Exception as e:
            logger.error(f"Error getting performance metrics: {e}")
            # Even in error case, try to calculate from workflows
            try:
                return self._calculate_metrics_from_workflows(user_id, agent_id)
            except:
                # Only use hardcoded as last resort
                return {
                    "success_rate": 0.0,
                    "error_rate": 0.0,
                    "avg_completion_time": 0.0
                }

    def _calculate_metrics_from_workflows(self, user_id: int, agent_id: str) -> Dict[str, float]:
        """Calculate metrics from workflow history"""
        try:
            stage_map = {
                "research": "research",
                "writing": "writing",
                "image": "image",
                "publishing": "publishing"
            }
            stage = stage_map.get(agent_id)

            # Get workflow statistics for this stage including timing data
            query = """
                SELECT 
                    COUNT(*) as total,
                    SUM(CASE WHEN completed_stages::jsonb ? %s THEN 1 ELSE 0 END) as completed,
                    SUM(CASE WHEN failed_stages::jsonb ? %s THEN 1 ELSE 0 END) as failed,
                    AVG(
                        CASE 
                            WHEN completed_stages::jsonb ? %s AND completed_at IS NOT NULL AND started_at IS NOT NULL
                            THEN EXTRACT(EPOCH FROM (completed_at - started_at)) / 60.0
                            ELSE NULL
                        END
                    ) as avg_duration_minutes
                FROM workflows
                WHERE user_id = %s 
                  AND stages::jsonb ? %s
                  AND created_at > NOW() - INTERVAL '7 days'
            """
            result = self.db.execute_query(query, (stage, stage, stage, user_id, stage), dict_cursor=True)
            
            if result and len(result) > 0:
                row = result[0]
                total = row.get('total', 0)
                completed = row.get('completed', 0)
                failed = row.get('failed', 0)
                avg_duration = row.get('avg_duration_minutes')

                # Calculate success and error rates
                if total > 0:
                    success_rate = (completed / total) * 100
                    error_rate = (failed / total) * 100
                else:
                    # No data yet, return 0 instead of fake data
                    success_rate = 0.0
                    error_rate = 0.0

                # Use actual average duration if available, otherwise estimate based on stage type
                if avg_duration and avg_duration > 0:
                    avg_completion_time = round(avg_duration, 1)
                else:
                    # Estimate based on typical stage durations (only when no real data)
                    stage_estimates = {
                        "research": 2.5,  # minutes
                        "writing": 1.5,
                        "image": 1.0,
                        "publishing": 0.5
                    }
                    avg_completion_time = stage_estimates.get(agent_id, 1.0)

                return {
                    "success_rate": round(success_rate, 1),
                    "error_rate": round(error_rate, 1),
                    "avg_completion_time": avg_completion_time
                }

            # No data at all - return zeros
            return {
                "success_rate": 0.0,
                "error_rate": 0.0,
                "avg_completion_time": 0.0
            }

        except Exception as e:
            logger.error(f"Error calculating metrics: {e}")
            return {
                "success_rate": 0.0,
                "error_rate": 0.0,
                "avg_completion_time": 0.0
            }

    def get_active_workflows(self, user_id: int) -> Dict[str, Any]:
        """
        Get all active workflows with progress information.
        
        Args:
            user_id: User ID
            
        Returns:
            Dictionary with active workflows
        """
        try:
            query = """
                SELECT 
                    workflow_id,
                    topic,
                    status,
                    stages,
                    current_stage,
                    completed_stages,
                    failed_stages,
                    created_at,
                    started_at,
                    updated_at
                FROM workflows
                WHERE user_id = %s 
                  AND status IN ('running', 'paused')
                ORDER BY updated_at DESC
            """
            results = self.db.execute_query(query, (user_id,), dict_cursor=True)

            workflows = []
            for row in results:
                workflow_id = row.get('workflow_id')
                topic = row.get('topic')
                status = row.get('status')
                stages = row.get('stages', [])
                current_stage = row.get('current_stage')
                completed_stages = row.get('completed_stages', [])
                failed_stages = row.get('failed_stages', [])
                created_at = row.get('created_at')

                # Build steps array
                steps = self._build_workflow_steps(
                    stages, current_stage, completed_stages, failed_stages
                )

                # Calculate progress
                progress = self._calculate_progress(stages, completed_stages)

                # Estimate remaining time
                estimated_time = self._estimate_remaining_time(stages, completed_stages)

                workflows.append({
                    "id": workflow_id,
                    "title": topic,
                    "status": status,
                    "steps": steps,
                    "progress": progress,
                    "estimated_time": estimated_time,
                    "created_at": created_at.isoformat() + 'Z' if created_at else None
                })

            return {"workflows": workflows}

        except Exception as e:
            logger.error(f"Error getting active workflows: {e}")
            raise

    def _build_workflow_steps(
        self, 
        stages: List[str], 
        current_stage: Optional[str],
        completed_stages: List[str],
        failed_stages: List[str]
    ) -> List[Dict[str, Any]]:
        """Build step information for a workflow"""
        steps = []
        
        stage_names = {
            "research": "research",
            "writing": "writing",
            "image": "image",
            "publishing": "publishing"
        }

        for stage in stages:
            stage_name = stage_names.get(stage, stage)
            
            # Determine status
            if stage in failed_stages:
                step_status = "error"
                duration = "Failed"
                result = "Error occurred"
            elif stage in completed_stages:
                step_status = "completed"
                duration = self._get_stage_duration(stage)
                result = self._get_stage_result(stage)
            elif stage == current_stage:
                step_status = "running"
                duration = "In progress"
                result = None
            else:
                step_status = "pending"
                duration = f"Estimated: {self._get_estimated_duration(stage)}"
                result = None

            steps.append({
                "name": stage_name,
                "status": step_status,
                "duration": duration,
                "result": result
            })

        return steps

    def _get_stage_duration(self, stage: str, workflow_id: Optional[str] = None) -> str:
        """Get duration for a completed stage"""
        # If we have a workflow_id, try to get actual duration
        if workflow_id:
            try:
                query = """
                    SELECT 
                        EXTRACT(EPOCH FROM (completed_at - started_at)) / 60.0 as duration_minutes
                    FROM workflows
                    WHERE workflow_id = %s
                      AND completed_stages::jsonb ? %s
                      AND completed_at IS NOT NULL
                      AND started_at IS NOT NULL
                """
                result = self.db.execute_query(query, (workflow_id, stage), dict_cursor=True)
                
                if result and len(result) > 0:
                    duration_minutes = result[0].get('duration_minutes')
                    if duration_minutes:
                        minutes = int(duration_minutes)
                        seconds = int((duration_minutes - minutes) * 60)
                        return f"{minutes} min {seconds} sec"
            except Exception as e:
                logger.error(f"Error getting stage duration: {e}")
        
        # Fallback to estimates only if no real data
        estimates = {
            "research": "2 min 15 sec",
            "writing": "1 min 30 sec",
            "image": "45 sec",
            "publishing": "30 sec"
        }
        return estimates.get(stage, "1 min")

    def _get_stage_result(self, stage: str) -> str:
        """Get result message for a completed stage"""
        results = {
            "research": "Research completed successfully",
            "writing": "Content generated",
            "image": "Image created",
            "publishing": "Published successfully"
        }
        return results.get(stage, "Completed")

    def _get_estimated_duration(self, stage: str) -> str:
        """Get estimated duration for a pending stage"""
        durations = {
            "research": "2 min",
            "writing": "1 min",
            "image": "1 min",
            "publishing": "30 sec"
        }
        return durations.get(stage, "1 min")

    def _calculate_progress(self, stages: List[str], completed_stages: List[str]) -> int:
        """Calculate workflow progress percentage"""
        if not stages:
            return 0
        
        completed_count = len([s for s in completed_stages if s in stages])
        total_count = len(stages)
        
        return int((completed_count / total_count) * 100)

    def _estimate_remaining_time(self, stages: List[str], completed_stages: List[str]) -> str:
        """Estimate remaining time for workflow"""
        remaining_stages = [s for s in stages if s not in completed_stages]
        
        if not remaining_stages:
            return "0 min"
        
        # Estimate based on number of remaining stages
        time_per_stage = {
            "research": 2,
            "writing": 1.5,
            "image": 1,
            "publishing": 0.5
        }
        
        total_minutes = sum(time_per_stage.get(s, 1) for s in remaining_stages)
        
        if total_minutes < 1:
            return "30 sec"
        elif total_minutes < 2:
            return "1 min"
        else:
            return f"{int(total_minutes)} min"
