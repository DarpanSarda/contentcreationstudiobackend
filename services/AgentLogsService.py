"""
Agent Logs Service - Handles agent activity logging
"""

from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import logging
from utils.DbManager import DbManager

logger = logging.getLogger(__name__)


class AgentLogsService:
    """Service for managing agent logs"""

    def __init__(self):
        self.db = DbManager()

    def log_activity(
        self,
        user_id: int,
        agent_name: str,
        level: str,
        message: str,
        workflow_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Log an agent activity.
        
        Args:
            user_id: User ID
            agent_name: Agent name (research, writing, image, publishing, orchestrator)
            level: Log level (info, warning, error)
            message: Log message
            workflow_id: Optional workflow ID
            details: Optional additional details as dict
            
        Returns:
            bool: Success status
        """
        try:
            import json
            
            query = """
                INSERT INTO agent_logs 
                (user_id, agent_name, workflow_id, level, message, details)
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            
            details_json = json.dumps(details) if details else '{}'
            
            # Use execute_update for INSERT (doesn't return results)
            self.db.execute_update(
                query,
                (user_id, agent_name, workflow_id, level, message, details_json)
            )
            
            return True

        except Exception as e:
            logger.error(f"Error logging agent activity: {e}")
            return False

    def record_metric(
        self,
        user_id: int,
        agent_id: str,
        metric_type: str,
        value: float,
        metadata: Optional[Dict[str, Any]] = None,
        cost: float = 1.0
    ) -> bool:
        """
        Record a performance metric for an agent.
        
        Args:
            user_id: User ID
            agent_id: Agent ID (research, writing, image, publishing)
            metric_type: Type of metric (success_rate, error_rate, avg_completion_time, tasks_completed, tasks_failed)
            value: Metric value
            metadata: Optional metadata as dict
            cost: Cost in USD for this task/metric
            
        Returns:
            bool: Success status
        """
        try:
            import json
            
            query = """
                INSERT INTO agent_metrics 
                (user_id, agent_id, metric_type, value, metadata, cost)
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            
            metadata_json = json.dumps(metadata) if metadata else '{}'
            
            self.db.execute_update(
                query,
                (user_id, agent_id, metric_type, value, metadata_json, cost)
            )
            
            return True

        except Exception as e:
            logger.error(f"Error recording metric: {e}")
            return False

    def record_stage_metrics(
        self,
        user_id: int,
        agent_id: str,
        success: bool,
        duration_seconds: float,
        workflow_id: Optional[str] = None,
        cost: float = 1.0
    ) -> None:
        """
        Record metrics for a completed workflow stage.
        
        Args:
            user_id: User ID
            agent_id: Agent ID
            success: Whether the stage succeeded
            duration_seconds: How long the stage took
            workflow_id: Optional workflow ID for metadata
            cost: Cost in USD for this stage execution
        """
        try:
            metadata = {"workflow_id": workflow_id} if workflow_id else {}
            
            # Record completion time
            self.record_metric(
                user_id=user_id,
                agent_id=agent_id,
                metric_type="avg_completion_time",
                value=round(duration_seconds / 60.0, 2),  # Convert to minutes
                metadata=metadata,
                cost=cost
            )
            
            # Record task completion or failure
            if success:
                self.record_metric(
                    user_id=user_id,
                    agent_id=agent_id,
                    metric_type="tasks_completed",
                    value=1,
                    metadata=metadata,
                    cost=cost
                )
            else:
                self.record_metric(
                    user_id=user_id,
                    agent_id=agent_id,
                    metric_type="tasks_failed",
                    value=1,
                    metadata=metadata,
                    cost=cost
                )
            
            logger.debug(f"Recorded metrics for {agent_id}: success={success}, duration={duration_seconds}s, cost=${cost}")

        except Exception as e:
            logger.error(f"Error recording stage metrics: {e}")
            # Don't fail the workflow if metrics recording fails

    def get_logs(
        self,
        user_id: int,
        agent: Optional[str] = None,
        level: Optional[str] = None,
        time_range: Optional[str] = None,
        limit: int = 50
    ) -> Dict[str, Any]:
        """
        Get agent logs with filtering.
        
        Args:
            user_id: User ID
            agent: Optional agent name filter
            level: Optional log level filter
            time_range: Optional time range (1h, 24h, 7d)
            limit: Maximum number of logs to return
            
        Returns:
            Dictionary with logs and counts
        """
        try:
            # Build query with filters
            query = """
                SELECT 
                    id,
                    agent_name,
                    workflow_id,
                    level,
                    message,
                    details,
                    created_at
                FROM agent_logs
                WHERE user_id = %s
            """
            params = [user_id]

            # Add agent filter
            if agent:
                query += " AND agent_name = %s"
                params.append(agent)

            # Add level filter
            if level:
                query += " AND level = %s"
                params.append(level)

            # Add time range filter
            if time_range:
                hours = self._parse_time_range(time_range)
                if hours:
                    query += " AND created_at > NOW() - INTERVAL '%s hours'"
                    params.append(hours)

            # Order and limit
            query += " ORDER BY created_at DESC LIMIT %s"
            params.append(limit)

            results = self.db.execute_query(query, tuple(params), dict_cursor=True)

            # Get total count (without limit)
            count_query = """
                SELECT COUNT(*) as total
                FROM agent_logs
                WHERE user_id = %s
            """
            count_params = [user_id]

            if agent:
                count_query += " AND agent_name = %s"
                count_params.append(agent)

            if level:
                count_query += " AND level = %s"
                count_params.append(level)

            if time_range:
                hours = self._parse_time_range(time_range)
                if hours:
                    count_query += " AND created_at > NOW() - INTERVAL '%s hours'"
                    count_params.append(hours)

            count_result = self.db.execute_query(
                count_query,
                tuple(count_params),
                dict_cursor=True
            )
            total = count_result[0].get('total', 0) if count_result else 0

            # Format logs for response
            logs = []
            for row in results:
                # Get workflow title if available
                workflow_title = None
                if row.get('workflow_id'):
                    workflow_title = self._get_workflow_title(row.get('workflow_id'))

                logs.append({
                    "id": f"log_{row.get('id')}",
                    "timestamp": row.get('created_at').isoformat() + 'Z' if row.get('created_at') else None,
                    "agent": self._format_agent_name(row.get('agent_name')),
                    "workflow": workflow_title,
                    "level": row.get('level'),
                    "message": row.get('message'),
                    "details": row.get('details', {})
                })

            return {
                "logs": logs,
                "total": total,
                "filtered": len(logs)
            }

        except Exception as e:
            logger.error(f"Error getting logs: {e}")
            raise

    def _parse_time_range(self, time_range: str) -> Optional[int]:
        """Parse time range string to hours"""
        time_map = {
            "1h": 1,
            "24h": 24,
            "7d": 168  # 7 days in hours
        }
        return time_map.get(time_range)

    def _get_workflow_title(self, workflow_id: str) -> Optional[str]:
        """Get workflow title by ID"""
        try:
            query = "SELECT topic FROM workflows WHERE workflow_id = %s"
            result = self.db.execute_query(query, (workflow_id,), dict_cursor=True)
            
            if result and len(result) > 0:
                return result[0].get('topic')
            return None

        except Exception as e:
            logger.error(f"Error getting workflow title: {e}")
            return None

    def _format_agent_name(self, agent_name: str) -> str:
        """Format agent name for display"""
        name_map = {
            "research": "Research Agent",
            "writing": "Writing Agent",
            "image": "Image Generation Agent",
            "publishing": "Publishing Agent",
            "orchestrator": "Orchestrator Agent"
        }
        return name_map.get(agent_name, agent_name)

    def cleanup_old_logs(self, days: int = 30) -> int:
        """
        Delete logs older than specified days.
        
        Args:
            days: Number of days to keep
            
        Returns:
            Number of logs deleted
        """
        try:
            query = """
                DELETE FROM agent_logs
                WHERE created_at < NOW() - INTERVAL '%s days'
            """
            
            result = self.db.execute_query(query, (days,), dict_cursor=False)
            
            logger.info(f"Cleaned up old logs (older than {days} days)")
            return result if result else 0

        except Exception as e:
            logger.error(f"Error cleaning up logs: {e}")
            return 0

    def get_agent_metrics(self, user_id: int) -> Dict[str, Any]:
        """
        Get performance metrics for all agents.
        
        Args:
            user_id: User ID
            
        Returns:
            Dictionary with metrics and statistics
        """
        try:
            metrics = []
            
            # Get metrics from agent_metrics table with trend calculation
            query = """
                WITH latest_metrics AS (
                    SELECT 
                        agent_id,
                        metric_type,
                        value,
                        created_at,
                        ROW_NUMBER() OVER (PARTITION BY agent_id, metric_type ORDER BY created_at DESC) as rn
                    FROM agent_metrics
                    WHERE user_id = %s
                      AND created_at > NOW() - INTERVAL '7 days'
                ),
                previous_metrics AS (
                    SELECT 
                        agent_id,
                        metric_type,
                        value as prev_value
                    FROM agent_metrics
                    WHERE user_id = %s
                      AND created_at > NOW() - INTERVAL '14 days'
                      AND created_at <= NOW() - INTERVAL '7 days'
                )
                SELECT 
                    l.agent_id,
                    l.metric_type,
                    l.value,
                    p.prev_value
                FROM latest_metrics l
                LEFT JOIN previous_metrics p ON l.agent_id = p.agent_id AND l.metric_type = p.metric_type
                WHERE l.rn = 1
            """
            results = self.db.execute_query(query, (user_id, user_id), dict_cursor=True)

            # Process metrics with real trend calculation
            for row in results:
                agent_id = row.get('agent_id')
                metric_type = row.get('metric_type')
                value = float(row.get('value', 0))
                prev_value = float(row.get('prev_value', 0)) if row.get('prev_value') else None
                
                # Calculate real trend
                if prev_value and prev_value > 0:
                    change = round(value - prev_value, 1)
                    trend = 'up' if change > 0 else ('down' if change < 0 else 'stable')
                else:
                    change = 0.0
                    trend = 'stable'
                
                metrics.append({
                    'agent_id': agent_id,
                    'metric': self._format_metric_type(metric_type),
                    'value': round(value, 1),
                    'change': change,
                    'trend': trend
                })

            # If no metrics in DB, calculate from workflows
            if not metrics:
                metrics = self._generate_metrics_from_workflows(user_id)

            # Calculate overall statistics
            statistics = self._calculate_statistics(user_id)

            return {
                "metrics": metrics,
                "statistics": statistics
            }

        except Exception as e:
            logger.error(f"Error getting agent metrics: {e}")
            raise

    def _format_metric_type(self, metric_type: str) -> str:
        """Format metric type for API response"""
        type_map = {
            "success_rate": "successRate",
            "error_rate": "errorRate",
            "avg_completion_time": "avgCompletionTime",
            "tasks_completed": "tasksCompleted",
            "tasks_failed": "tasksFailed"
        }
        return type_map.get(metric_type, metric_type)

    def _generate_metrics_from_workflows(self, user_id: int) -> List[Dict[str, Any]]:
        """Calculate metrics from workflow data when no metrics exist yet"""
        try:
            metrics = []
            agents = ["research", "writing", "image", "publishing"]

            for agent_id in agents:
                # Map agent to workflow stage
                stage_map = {
                    "research": "research",
                    "writing": "writing",
                    "image": "image",
                    "publishing": "publishing"
                }
                stage = stage_map.get(agent_id)

                # Calculate real metrics from workflows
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
                        ) as avg_duration
                    FROM workflows
                    WHERE user_id = %s
                      AND stages::jsonb ? %s
                      AND created_at > NOW() - INTERVAL '7 days'
                """
                result = self.db.execute_query(
                    query,
                    (stage, stage, stage, user_id, stage),
                    dict_cursor=True
                )

                if result and len(result) > 0:
                    row = result[0]
                    total = row.get('total', 0)
                    completed = row.get('completed', 0)
                    failed = row.get('failed', 0)
                    avg_duration = row.get('avg_duration')

                    # Only add metrics if we have data
                    if total > 0:
                        # Success rate
                        success_rate = (completed / total) * 100 if total > 0 else 0
                        metrics.append({
                            "agent_id": agent_id,
                            "metric": "successRate",
                            "value": round(success_rate, 1),
                            "change": 0.0,
                            "trend": "stable"
                        })

                        # Avg completion time (only if we have duration data)
                        if avg_duration and avg_duration > 0:
                            metrics.append({
                                "agent_id": agent_id,
                                "metric": "avgCompletionTime",
                                "value": round(avg_duration, 1),
                                "change": 0.0,
                                "trend": "stable"
                            })

            return metrics

        except Exception as e:
            logger.error(f"Error generating metrics from workflows: {e}")
            return []  # Return empty list instead of mock data

    def _calculate_statistics(self, user_id: int) -> Dict[str, Any]:
        """Calculate overall statistics from real data"""
        try:
            # Get workflow statistics with actual task counts
            query = """
                SELECT 
                    COUNT(*) as total_workflows,
                    AVG(EXTRACT(EPOCH FROM (completed_at - started_at))/60) as avg_duration,
                    SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) as completed_count,
                    SUM(
                        COALESCE(jsonb_array_length(completed_stages), 0) + 
                        COALESCE(jsonb_array_length(failed_stages), 0)
                    ) as total_tasks
                FROM workflows
                WHERE user_id = %s
                  AND started_at IS NOT NULL
                  AND created_at > NOW() - INTERVAL '24 hours'
            """
            result = self.db.execute_query(query, (user_id,), dict_cursor=True)

            if result and len(result) > 0:
                row = result[0]
                total_workflows = row.get('total_workflows', 0)
                avg_duration = row.get('avg_duration')
                completed_count = row.get('completed_count', 0)
                total_tasks = row.get('total_tasks', 0)
            else:
                total_workflows = 0
                avg_duration = None
                completed_count = 0
                total_tasks = 0

            # Calculate tasks per hour from actual task count
            tasks_per_hour = total_tasks if total_tasks and total_tasks > 0 else 0

            # Calculate accuracy from completion rate
            ai_accuracy = (completed_count / total_workflows * 100) if total_workflows > 0 else 0

            # Calculate average cost per task from agent_metrics
            cost_query = """
                SELECT 
                    AVG(cost) as avg_cost,
                    COUNT(*) as task_count
                FROM agent_metrics
                WHERE user_id = %s
                  AND metric_type IN ('tasks_completed', 'tasks_failed')
                  AND created_at > NOW() - INTERVAL '24 hours'
                  AND cost > 0
            """
            cost_result = self.db.execute_query(cost_query, (user_id,), dict_cursor=True)
            
            if cost_result and len(cost_result) > 0:
                cost_row = cost_result[0]
                avg_cost = cost_row.get('avg_cost')
                cost_per_task = round(float(avg_cost), 2) if avg_cost else 0.0
            else:
                cost_per_task = 0.0

            return {
                "tasks_per_hour": tasks_per_hour,
                "avg_duration": round(avg_duration, 1) if avg_duration else 0.0,
                "cost_per_task": cost_per_task,
                "ai_accuracy": round(ai_accuracy, 1)
            }

        except Exception as e:
            logger.error(f"Error calculating statistics: {e}")
            # Return zeros instead of mock data
            return {
                "tasks_per_hour": 0,
                "avg_duration": 0.0,
                "cost_per_task": 0.0,
                "ai_accuracy": 0.0
            }
