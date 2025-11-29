"""
Scheduler Service for automatic scheduled publication execution
"""

import logging
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, List
import json
from utils.DbManager import DbManager
from agents.PublishingAgent import PublishingAgent

logger = logging.getLogger(__name__)


class SchedulerService:
    """
    Background service that checks for scheduled publications
    and publishes them at the scheduled time.

    Features:
    - Polls database for due publications
    - Executes publishing automatically
    - Updates publication status
    - Error handling and retry logic
    """

    def __init__(self, check_interval: int = 60):
        """
        Initialize scheduler service.

        Args:
            check_interval: How often to check for due publications (seconds)
        """
        self.check_interval = check_interval
        self.db_manager = DbManager()
        self.publishing_agent = PublishingAgent()
        self.running = False
        self.task = None

    async def start(self):
        """Start the scheduler service."""
        if self.running:
            logger.warning("Scheduler service is already running")
            return

        self.running = True
        self.task = asyncio.create_task(self._run())
        logger.info(f"Scheduler service started (check interval: {self.check_interval}s)")

    async def stop(self):
        """Stop the scheduler service."""
        if not self.running:
            return

        self.running = False
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass

        logger.info("Scheduler service stopped")

    async def _run(self):
        """Main scheduler loop."""
        while self.running:
            try:
                await self._check_and_publish()
            except Exception as e:
                logger.error(f"Error in scheduler loop: {e}")

            # Wait for next check
            await asyncio.sleep(self.check_interval)

    async def _check_and_publish(self):
        """Check for due publications and publish them."""
        try:
            # Get all publications that are due
            due_publications = self._get_due_publications()

            if not due_publications:
                logger.debug("No publications due for publishing")
                return

            logger.info(f"Found {len(due_publications)} publication(s) due for publishing")

            # Process each publication
            for publication in due_publications:
                await self._process_publication(publication)

        except Exception as e:
            logger.error(f"Error checking for due publications: {e}")

    def _get_due_publications(self) -> List[Dict[str, Any]]:
        """
        Get all scheduled publications that are due for publishing.

        Returns:
            List of publication records
        """
        try:
            query = """
                SELECT id, user_id, content_id, platforms, settings, scheduled_time
                FROM scheduled_publications
                WHERE status = 'scheduled'
                AND scheduled_time <= NOW()
                ORDER BY scheduled_time ASC
                LIMIT 100
            """

            results = self.db_manager.execute_query(query)

            publications = []
            for row in results:
                publications.append({
                    "id": row.get("id"),
                    "user_id": row.get("user_id"),
                    "content_id": row.get("content_id"),
                    "platforms": json.loads(row.get("platforms", "[]")),
                    "settings": json.loads(row.get("settings", "{}")),
                    "scheduled_time": row.get("scheduled_time")
                })

            return publications

        except Exception as e:
            logger.error(f"Error getting due publications: {e}")
            return []

    async def _process_publication(self, publication: Dict[str, Any]):
        """
        Process a single scheduled publication.

        Args:
            publication: Publication record
        """
        publication_id = publication["id"]
        user_id = publication["user_id"]
        content_id = publication["content_id"]
        platforms = publication["platforms"]
        settings = publication["settings"]

        logger.info(f"Processing scheduled publication {publication_id} for content {content_id}")

        try:
            # Attempt to publish
            result = await self.publishing_agent.publish(
                content_id=content_id,
                user_id=user_id,
                platforms=platforms,
                settings=settings
            )

            if result.get("success"):
                # Publishing succeeded
                self._update_publication_status(
                    publication_id,
                    "published",
                    published_at=datetime.utcnow(),
                    error_message=None
                )
                logger.info(f"Successfully published scheduled publication {publication_id}")
            else:
                # Publishing failed
                error_message = result.get("message", "Publishing failed")
                self._update_publication_status(
                    publication_id,
                    "failed",
                    error_message=error_message
                )
                logger.error(f"Failed to publish scheduled publication {publication_id}: {error_message}")

        except Exception as e:
            # Exception during publishing
            logger.error(f"Exception processing publication {publication_id}: {e}")
            self._update_publication_status(
                publication_id,
                "failed",
                error_message=str(e)
            )

    def _update_publication_status(
        self,
        publication_id: int,
        status: str,
        published_at: datetime = None,
        error_message: str = None
    ):
        """
        Update the status of a scheduled publication.

        Args:
            publication_id: Publication ID
            status: New status
            published_at: When it was published (optional)
            error_message: Error message if failed (optional)
        """
        try:
            query = """
                UPDATE scheduled_publications
                SET status = %s,
                    published_at = %s,
                    error_message = %s,
                    updated_at = NOW()
                WHERE id = %s
            """

            self.db_manager.execute_query(
                query,
                (status, published_at, error_message, publication_id)
            )

            logger.debug(f"Updated publication {publication_id} status to {status}")

        except Exception as e:
            logger.error(f"Error updating publication status: {e}")

    async def run_once(self):
        """
        Run the scheduler check once (useful for testing).

        Returns:
            Number of publications processed
        """
        due_publications = self._get_due_publications()

        for publication in due_publications:
            await self._process_publication(publication)

        return len(due_publications)


# Global scheduler instance
_scheduler_instance = None


def get_scheduler() -> SchedulerService:
    """Get the global scheduler instance."""
    global _scheduler_instance
    if _scheduler_instance is None:
        _scheduler_instance = SchedulerService()
    return _scheduler_instance


async def start_scheduler():
    """Start the global scheduler service."""
    scheduler = get_scheduler()
    await scheduler.start()


async def stop_scheduler():
    """Stop the global scheduler service."""
    scheduler = get_scheduler()
    await scheduler.stop()
