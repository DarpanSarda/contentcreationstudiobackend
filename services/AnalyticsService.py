"""
Analytics Service - Handles analytics data aggregation and time-series queries
"""

from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import logging
from utils.DbManager import DbManager

logger = logging.getLogger(__name__)


class AnalyticsService:
    """Service for analytics data and time-series metrics"""

    def __init__(self):
        self.db = DbManager()

    def get_time_series_data(
        self,
        user_id: int,
        metric: str = "views",
        days: int = 30
    ) -> Dict[str, Any]:
        """
        Get time-series analytics data for specified metric.
        
        Args:
            user_id: User ID
            metric: Metric type (views, engagement, tasks, cost)
            days: Number of days to retrieve
            
        Returns:
            dict: Time-series data with daily aggregations
        """
        try:
            # Calculate date range
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)

            # Get data based on metric type
            if metric == "views":
                data = self._get_views_time_series(user_id, start_date, end_date)
            elif metric == "engagement":
                data = self._get_engagement_time_series(user_id, start_date, end_date)
            elif metric == "tasks":
                data = self._get_tasks_time_series(user_id, start_date, end_date)
            elif metric == "cost":
                data = self._get_cost_time_series(user_id, start_date, end_date)
            else:
                # Default to views
                data = self._get_views_time_series(user_id, start_date, end_date)

            return {
                "data": data,
                "metric": metric,
                "days": days,
                "total_data_points": len(data)
            }

        except Exception as e:
            logger.error(f"Error getting time-series data: {e}")
            raise

    def _get_views_time_series(
        self,
        user_id: int,
        start_date: datetime,
        end_date: datetime
    ) -> List[Dict[str, Any]]:
        """Get views time-series data from content_views table"""
        try:
            query = """
                SELECT 
                    DATE(cv.viewed_at) as date,
                    COUNT(DISTINCT cv.id) as views,
                    COUNT(DISTINCT cv.viewer_ip) as unique_viewers
                FROM content_views cv
                JOIN content c ON cv.content_id = c.id
                WHERE c.user_id = %s
                  AND cv.viewed_at >= %s
                  AND cv.viewed_at <= %s
                GROUP BY DATE(cv.viewed_at)
                ORDER BY date ASC
            """
            
            results = self.db.execute_query(
                query,
                (user_id, start_date, end_date),
                dict_cursor=True
            )

            # Fill in missing dates with 0
            data = []
            current_date = start_date
            result_dict = {r['date']: r for r in results} if results else {}
            
            while current_date <= end_date:
                date_key = current_date.date()
                row = result_dict.get(date_key, {})
                data.append({
                    "date": current_date.strftime("%m/%d"),
                    "views": row.get('views', 0),
                    "unique_viewers": row.get('unique_viewers', 0)
                })
                current_date += timedelta(days=1)
            
            return data

        except Exception as e:
            logger.error(f"Error getting views time-series: {e}")
            return []

    def _get_engagement_time_series(
        self,
        user_id: int,
        start_date: datetime,
        end_date: datetime
    ) -> List[Dict[str, Any]]:
        """Get engagement time-series data from content_engagement table"""
        try:
            query = """
                SELECT 
                    DATE(ce.created_at) as date,
                    COUNT(*) as total_engagement,
                    COUNT(*) FILTER (WHERE ce.engagement_type = 'click') as clicks,
                    COUNT(*) FILTER (WHERE ce.engagement_type = 'share') as shares,
                    COUNT(*) FILTER (WHERE ce.engagement_type = 'like') as likes
                FROM content_engagement ce
                JOIN content c ON ce.content_id = c.id
                WHERE c.user_id = %s
                  AND ce.created_at >= %s
                  AND ce.created_at <= %s
                GROUP BY DATE(ce.created_at)
                ORDER BY date ASC
            """
            
            results = self.db.execute_query(
                query,
                (user_id, start_date, end_date),
                dict_cursor=True
            )

            # Fill in missing dates with 0
            data = []
            current_date = start_date
            result_dict = {r['date']: r for r in results} if results else {}
            
            while current_date <= end_date:
                date_key = current_date.date()
                row = result_dict.get(date_key, {})
                data.append({
                    "date": current_date.strftime("%m/%d"),
                    "engagement": row.get('total_engagement', 0),
                    "clicks": row.get('clicks', 0),
                    "shares": row.get('shares', 0),
                    "likes": row.get('likes', 0)
                })
                current_date += timedelta(days=1)
            
            return data

        except Exception as e:
            logger.error(f"Error getting engagement time-series: {e}")
            return []

    def _get_tasks_time_series(
        self,
        user_id: int,
        start_date: datetime,
        end_date: datetime
    ) -> List[Dict[str, Any]]:
        """Get tasks completed time-series from agent_metrics"""
        try:
            query = """
                SELECT 
                    DATE(created_at) as date,
                    COUNT(*) as tasks_completed
                FROM agent_metrics
                WHERE user_id = %s
                  AND metric_type = 'tasks_completed'
                  AND created_at >= %s
                  AND created_at <= %s
                GROUP BY DATE(created_at)
                ORDER BY date ASC
            """
            
            results = self.db.execute_query(
                query,
                (user_id, start_date, end_date),
                dict_cursor=True
            )

            # Fill in missing dates with 0
            data = []
            current_date = start_date
            result_dict = {r['date']: r['tasks_completed'] for r in results} if results else {}
            
            while current_date <= end_date:
                date_key = current_date.date()
                data.append({
                    "date": current_date.strftime("%m/%d"),
                    "tasks": result_dict.get(date_key, 0)
                })
                current_date += timedelta(days=1)
            
            return data

        except Exception as e:
            logger.error(f"Error getting tasks time-series: {e}")
            return []

    def _get_cost_time_series(
        self,
        user_id: int,
        start_date: datetime,
        end_date: datetime
    ) -> List[Dict[str, Any]]:
        """Get cost time-series from agent_metrics"""
        try:
            query = """
                SELECT 
                    DATE(created_at) as date,
                    SUM(cost) as total_cost,
                    COUNT(*) as task_count
                FROM agent_metrics
                WHERE user_id = %s
                  AND created_at >= %s
                  AND created_at <= %s
                GROUP BY DATE(created_at)
                ORDER BY date ASC
            """
            
            results = self.db.execute_query(
                query,
                (user_id, start_date, end_date),
                dict_cursor=True
            )

            # Fill in missing dates with 0
            data = []
            current_date = start_date
            result_dict = {r['date']: r for r in results} if results else {}
            
            while current_date <= end_date:
                date_key = current_date.date()
                row = result_dict.get(date_key, {})
                data.append({
                    "date": current_date.strftime("%m/%d"),
                    "cost": float(row.get('total_cost', 0)),
                    "tasks": row.get('task_count', 0)
                })
                current_date += timedelta(days=1)
            
            return data

        except Exception as e:
            logger.error(f"Error getting cost time-series: {e}")
            return []
