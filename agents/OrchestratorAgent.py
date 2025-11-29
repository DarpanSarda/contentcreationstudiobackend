import logging
import time
import uuid
from typing import Dict, Any, Optional, List
from datetime import datetime
from agents.ImageAgent import ImageGenerationAgent
from agents.ResearchAgent import ResearchAgent
from agents.WritingAgent import WritingAgent
from agents.PublishingAgent import PublishingAgent
import json

logger = logging.getLogger(__name__)

class OrchestratorAgent:
    """
    Orchestrates the end-to-end content creation pipeline.

    Pipeline stages:
    1. Research - Gather information on topic
    2. Writing - Generate content from research
    3. Image Generation - Create visuals for content
    4. Publishing - Publish to platforms
    """

    def __init__(self):
        self.research_agent = ResearchAgent()
        self.writing_agent = WritingAgent()
        self.image_agent = ImageGenerationAgent()
        self.publishing_agent = PublishingAgent()

    async def execute_pipeline(
        self,
        user_id: int,
        topic: str,
        stages: Optional[List[str]] = None,
        options: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Execute the complete content creation pipeline.

        Args:
            user_id: User ID
            topic: Content topic
            stages: List of stages to execute (default: all)
            options: Stage-specific options
                - research_options: {depth, sources, max_results}
                - writing_options: {content_type, tone, length, use_brand_voice}
                - image_options: {style, aspect_ratio, num_images}
                - publishing_options: {platforms, settings}

        Returns:
            Dict with pipeline results and metadata
        """
        start_time = datetime.now()
        workflow_id = str(uuid.uuid4())

        logger.info(f"Starting pipeline {workflow_id} for user {user_id}, topic: {topic}")

        # Default to all stages if not specified
        if stages is None:
            stages = ["research", "writing", "image", "publishing"]

        # Initialize options
        options = options or {}

        # Initialize workflow state
        workflow_state = {
            "workflow_id": workflow_id,
            "user_id": user_id,
            "topic": topic,
            "stages": stages,
            "current_stage": None,
            "completed_stages": [],
            "failed_stages": [],
            "results": {},
            "errors": {},
            "started_at": start_time.isoformat(),
            "completed_at": None,
            "status": "running"
        }

        try:
            # Save initial workflow state
            await self._save_workflow_state(workflow_state)

            # Stage 1: Research
            if "research" in stages:
                # Check for cancellation
                if await self._is_cancelled(workflow_id):
                    logger.info(f"Workflow {workflow_id} cancelled before research stage")
                    await self._finalize_workflow(workflow_state, "cancelled")
                    return {
                        "success": False,
                        "error": "WORKFLOW_CANCELLED",
                        "message": "Workflow was cancelled",
                        "workflow_id": workflow_id,
                        "completed_stages": workflow_state["completed_stages"],
                        "failed_stages": workflow_state["failed_stages"]
                    }

                research_result = await self._execute_research_stage(
                    workflow_state, topic, user_id, options.get("research_options", {})
                )

                if not research_result.get("success"):
                    workflow_state["failed_stages"].append("research")
                    workflow_state["errors"]["research"] = research_result.get("error")

                    # If research fails, stop pipeline
                    logger.error(f"Research stage failed for workflow {workflow_id}")
                    await self._finalize_workflow(workflow_state, "failed")
                    return workflow_state

                workflow_state["completed_stages"].append("research")
                workflow_state["results"]["research"] = research_result

            # Stage 2: Writing
            if "writing" in stages:
                # Check for cancellation
                if await self._is_cancelled(workflow_id):
                    logger.info(f"Workflow {workflow_id} cancelled before writing stage")
                    await self._finalize_workflow(workflow_state, "cancelled")
                    return {
                        "success": False,
                        "error": "WORKFLOW_CANCELLED",
                        "message": "Workflow was cancelled",
                        "workflow_id": workflow_id,
                        "completed_stages": workflow_state["completed_stages"],
                        "failed_stages": workflow_state["failed_stages"]
                    }
                writing_result = await self._execute_writing_stage(
                    workflow_state, topic, user_id, options.get("writing_options", {})
                )

                if not writing_result.get("success"):
                    workflow_state["failed_stages"].append("writing")
                    workflow_state["errors"]["writing"] = writing_result.get("error")

                    # If writing fails, stop pipeline
                    logger.error(f"Writing stage failed for workflow {workflow_id}")
                    await self._finalize_workflow(workflow_state, "failed")
                    return workflow_state

                workflow_state["completed_stages"].append("writing")
                workflow_state["results"]["writing"] = writing_result

            # Stage 3: Image Generation
            if "image" in stages:
                # Check for cancellation
                if await self._is_cancelled(workflow_id):
                    logger.info(f"Workflow {workflow_id} cancelled before image stage")
                    await self._finalize_workflow(workflow_state, "cancelled")
                    return {
                        "success": False,
                        "error": "WORKFLOW_CANCELLED",
                        "message": "Workflow was cancelled",
                        "workflow_id": workflow_id,
                        "completed_stages": workflow_state["completed_stages"],
                        "failed_stages": workflow_state["failed_stages"]
                    }

                image_result = await self._execute_image_stage(
                    workflow_state, topic, user_id, options.get("image_options", {})
                )

                if not image_result.get("success"):
                    workflow_state["failed_stages"].append("image")
                    workflow_state["errors"]["image"] = image_result.get("error")

                    # Image generation failure is non-fatal - continue pipeline
                    logger.warning(f"Image stage failed for workflow {workflow_id}, continuing...")
                else:
                    workflow_state["completed_stages"].append("image")
                    workflow_state["results"]["image"] = image_result

            # Stage 4: Publishing
            if "publishing" in stages:
                # Check for cancellation
                if await self._is_cancelled(workflow_id):
                    logger.info(f"Workflow {workflow_id} cancelled before publishing stage")
                    await self._finalize_workflow(workflow_state, "cancelled")
                    return {
                        "success": False,
                        "error": "WORKFLOW_CANCELLED",
                        "message": "Workflow was cancelled",
                        "workflow_id": workflow_id,
                        "completed_stages": workflow_state["completed_stages"],
                        "failed_stages": workflow_state["failed_stages"]
                    }
                publishing_result = await self._execute_publishing_stage(
                    workflow_state, user_id, options.get("publishing_options", {})
                )

                if not publishing_result.get("success"):
                    workflow_state["failed_stages"].append("publishing")
                    workflow_state["errors"]["publishing"] = publishing_result.get("error")

                    # Publishing failure is non-fatal
                    logger.warning(f"Publishing stage failed for workflow {workflow_id}")
                else:
                    workflow_state["completed_stages"].append("publishing")
                    workflow_state["results"]["publishing"] = publishing_result

            # Finalize workflow
            await self._finalize_workflow(workflow_state, "completed")

            # Calculate duration
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            logger.info(f"Pipeline {workflow_id} completed in {duration:.2f} seconds")

            return {
                "success": True,
                "workflow_id": workflow_id,
                "topic": topic,
                "completed_stages": workflow_state["completed_stages"],
                "failed_stages": workflow_state["failed_stages"],
                "results": workflow_state["results"],
                "errors": workflow_state["errors"],
                "duration": duration,
                "status": workflow_state["status"]
            }

        except Exception as e:
            logger.error(f"Pipeline {workflow_id} error: {e}")
            workflow_state["status"] = "error"
            workflow_state["errors"]["pipeline"] = str(e)
            await self._save_workflow_state(workflow_state)

            return {
                "success": False,
                "error": "PIPELINE_ERROR",
                "message": f"Pipeline execution failed: {str(e)}",
                "workflow_id": workflow_id,
                "completed_stages": workflow_state["completed_stages"],
                "failed_stages": workflow_state["failed_stages"]
            }

    async def _execute_research_stage(
        self,
        workflow_state: Dict[str, Any],
        topic: str,
        user_id: int,
        options: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute research stage."""
        logger.info(f"Starting research stage for workflow {workflow_state['workflow_id']}")
        workflow_state["current_stage"] = "research"
        await self._save_workflow_state(workflow_state)

        try:
            # Prepare research options
            research_options = {
                "topic": topic,
                "depth": options.get("depth", "medium"),
                "sources": options.get("sources", ["web", "academic"]),
                "max_results": options.get("max_results", 10)
            }

            # Execute research
            result = await self.research_agent.research(
                topic=topic,
                user_id=user_id,
                depth=research_options.get("depth")
            )

            if result.get("success"):
                logger.info(f"Research stage completed: research_id={result.get('research_id')}")
                return {
                    "success": True,
                    "research_id": result.get("research_id"),
                    "summary": result.get("summary"),
                    "sources_count": len(result.get("data", {}).get("sources", []))
                }
            else:
                logger.error(f"Research stage failed: {result.get('message')}")
                return {
                    "success": False,
                    "error": result.get("error", "RESEARCH_FAILED"),
                    "message": result.get("message", "Research failed")
                }

        except Exception as e:
            logger.error(f"Research stage error: {e}")
            return {
                "success": False,
                "error": "RESEARCH_ERROR",
                "message": str(e)
            }

    async def _execute_writing_stage(
        self,
        workflow_state: Dict[str, Any],
        topic: str,
        user_id: int,
        options: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute writing stage."""
        logger.info(f"Starting writing stage for workflow {workflow_state['workflow_id']}")
        workflow_state["current_stage"] = "writing"
        await self._save_workflow_state(workflow_state)

        try:
            # Get research_id from previous stage if available
            research_id = None
            if "research" in workflow_state["results"]:
                research_id = workflow_state["results"]["research"].get("research_id")

            # Prepare writing options
            writing_options = {
                "topic": topic,
                "content_type": options.get("content_type", "article"),
                "tone": options.get("tone", "professional"),
                "length": options.get("length", "medium"),
                "include_seo": options.get("include_seo", True),
                "use_brand_voice": options.get("use_brand_voice", False)
            }

            # Execute writing
            result = await self.writing_agent.write(
                research_id=research_id,
                user_id=user_id,
                options=writing_options
            )

            if result.get("success"):
                content_data = result.get("data", {})
                logger.info(f"Writing stage completed: content_id={result.get('content_id')}")
                return {
                    "success": True,
                    "content_id": result.get("content_id"),
                    "title": content_data.get("title"),
                    "word_count": content_data.get("word_count"),
                    "seo": content_data.get("seo")
                }
            else:
                logger.error(f"Writing stage failed: {result.get('message')}")
                return {
                    "success": False,
                    "error": result.get("error", "WRITING_FAILED"),
                    "message": result.get("message", "Writing failed")
                }

        except Exception as e:
            logger.error(f"Writing stage error: {e}")
            return {
                "success": False,
                "error": "WRITING_ERROR",
                "message": str(e)
            }

    async def _execute_image_stage(
        self,
        workflow_state: Dict[str, Any],
        topic: str,
        user_id: int,
        options: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute image generation stage."""
        logger.info(f"Starting image stage for workflow {workflow_state['workflow_id']}")
        workflow_state["current_stage"] = "image"
        await self._save_workflow_state(workflow_state)

        try:
            # Generate image prompt from topic or content
            prompt = options.get("prompt")

            if not prompt:
                # Use topic or content title as base for prompt
                if "writing" in workflow_state["results"]:
                    title = workflow_state["results"]["writing"].get("title", topic)
                    prompt = f"professional featured image for article: {title}"
                else:
                    prompt = f"professional illustration for: {topic}"

            # Prepare image options
            image_options = {
                "prompt": prompt,
                "style": options.get("style", "realistic"),
                "aspect_ratio": options.get("aspect_ratio", "16:9"),
                "num_images": options.get("num_images", 1),
                "enhance_prompt": options.get("enhance_prompt", True)
            }

            # Execute image generation
            result = await self.image_agent.generate(
                user_id=user_id,
                options=image_options
            )

            if result.get("success"):
                image_data = result.get("data", {})
                logger.info(f"Image stage completed: image_id={result.get('image_id')}")
                return {
                    "success": True,
                    "image_id": result.get("image_id"),
                    "images": image_data.get("images", []),
                    "metadata": result.get("metadata")
                }
            else:
                logger.error(f"Image stage failed: {result.get('message')}")
                return {
                    "success": False,
                    "error": result.get("error", "IMAGE_GENERATION_FAILED"),
                    "message": result.get("message", "Image generation failed")
                }

        except Exception as e:
            logger.error(f"Image stage error: {e}")
            return {
                "success": False,
                "error": "IMAGE_ERROR",
                "message": str(e)
            }

    async def _execute_publishing_stage(
        self,
        workflow_state: Dict[str, Any],
        user_id: int,
        options: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute publishing stage."""
        logger.info(f"Starting publishing stage for workflow {workflow_state['workflow_id']}")
        workflow_state["current_stage"] = "publishing"
        await self._save_workflow_state(workflow_state)

        try:
            # Get content_id from writing stage
            if "writing" not in workflow_state["results"]:
                return {
                    "success": False,
                    "error": "NO_CONTENT",
                    "message": "No content available to publish. Writing stage required."
                }

            content_id = workflow_state["results"]["writing"].get("content_id")

            if not content_id:
                return {
                    "success": False,
                    "error": "INVALID_CONTENT_ID",
                    "message": "Content ID not found in writing results"
                }

            # Get platforms
            platforms = options.get("platforms", [])

            if not platforms:
                return {
                    "success": False,
                    "error": "NO_PLATFORMS",
                    "message": "No publishing platforms specified"
                }

            # Execute publishing
            result = await self.publishing_agent.publish(
                content_id=content_id,
                user_id=user_id,
                platforms=platforms,
                settings=options.get("settings")
            )

            if result.get("success"):
                logger.info(f"Publishing stage completed: {len(platforms)} platforms")
                return {
                    "success": True,
                    "platforms": platforms,
                    "results": result.get("results"),
                    "summary": result.get("summary")
                }
            else:
                logger.error(f"Publishing stage failed: {result.get('message')}")
                return {
                    "success": False,
                    "error": result.get("error", "PUBLISHING_FAILED"),
                    "message": result.get("message", "Publishing failed"),
                    "results": result.get("results")
                }

        except Exception as e:
            logger.error(f"Publishing stage error: {e}")
            return {
                "success": False,
                "error": "PUBLISHING_ERROR",
                "message": str(e)
            }

    async def _save_workflow_state(self, workflow_state: Dict[str, Any]) -> None:
        """Save workflow state to database."""
        try:
            from utils.DbManager import DbManager
            import json

            db = DbManager()

            try:
                # Use INSERT ... ON CONFLICT to handle upsert
                upsert_query = """
                    INSERT INTO workflows
                    (workflow_id, user_id, topic, stages, current_stage, completed_stages,
                     failed_stages, results, errors, status, started_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (workflow_id)
                    DO UPDATE SET
                        current_stage = EXCLUDED.current_stage,
                        completed_stages = EXCLUDED.completed_stages,
                        failed_stages = EXCLUDED.failed_stages,
                        results = EXCLUDED.results,
                        errors = EXCLUDED.errors,
                        status = EXCLUDED.status,
                        updated_at = NOW()
                """
                db.execute_update(
                    upsert_query,
                    (
                        workflow_state["workflow_id"],
                        workflow_state["user_id"],
                        workflow_state["topic"],
                        json.dumps(workflow_state["stages"]),
                        workflow_state.get("current_stage"),
                        json.dumps(workflow_state.get("completed_stages", [])),
                        json.dumps(workflow_state.get("failed_stages", [])),
                        json.dumps(workflow_state.get("results", {})),
                        json.dumps(workflow_state.get("errors", {})),
                        workflow_state["status"],
                        workflow_state["started_at"]
                    )
                )

                logger.debug(f"Workflow state saved: {workflow_state['workflow_id']}")

            finally:
                db.close_connection()

        except Exception as e:
            logger.error(f"Error saving workflow state: {e}")
            # Don't fail the pipeline if state save fails

    async def _finalize_workflow(self, workflow_state: Dict[str, Any], status: str) -> None:
        """Finalize workflow with completion status."""
        workflow_state["status"] = status
        workflow_state["completed_at"] = datetime.now().isoformat()
        workflow_state["current_stage"] = None

        await self._save_workflow_state(workflow_state)

        logger.info(f"Workflow {workflow_state['workflow_id']} finalized with status: {status}")

    def _parse_json_field(self, value, default):
        """
        Safely parse a database JSON/JSONB field.

        - If value is None → return default
        - If value already a list/dict → return as-is
        - If value is bytes/bytearray → decode then parse
        - If value is a JSON string → parse with json.loads
        - Otherwise → return default
        """
        import json

        if value is None:
            return default

        # If already parsed JSON from DB (common with JSON/JSONB)
        if isinstance(value, (list, dict)):
            return value

        # If bytes/bytearray (some DBs return bytes for JSON)
        if isinstance(value, (bytes, bytearray)):
            try:
                value = value.decode("utf-8")
            except Exception:
                return default

        # Parse JSON string
        if isinstance(value, str):
            value = value.strip()
            if value == "":
                return default
            try:
                return json.loads(value)
            except Exception:
                return default

        # Unknown type → return default
        return default


    async def get_workflow_status(self, workflow_id: str, user_id: int) -> Dict[str, Any]:
        try:
            from utils.DbManager import DbManager
            import json

            db = DbManager()

            query = """
                SELECT workflow_id, topic, stages, current_stage, completed_stages,
                    failed_stages, results, errors, status, started_at,
                    completed_at, created_at
                FROM workflows
                WHERE workflow_id = %s AND user_id = %s
            """

            result = db.execute_query(query, (workflow_id, user_id))

            if not result:
                return {
                    "success": False,
                    "error": "NOT_FOUND",
                    "message": f"Workflow {workflow_id} not found"
                }

            workflow = result[0]
            # debug print is fine during dev
            print("Workflow data: ", workflow)

            return {
                "success": True,
                "workflow": {
                    "workflow_id": workflow.get("workflow_id"),
                    "topic": workflow.get("topic"),
                    "stages": self._parse_json_field(workflow.get("stages"), []),
                    "current_stage": workflow.get("current_stage"),
                    "completed_stages": self._parse_json_field(workflow.get("completed_stages"), []),
                    "failed_stages": self._parse_json_field(workflow.get("failed_stages"), []),
                    "results": self._parse_json_field(workflow.get("results"), {}),
                    "errors": self._parse_json_field(workflow.get("errors"), {}),
                    "status": workflow.get("status"),
                    "started_at": workflow.get("started_at"),
                    "completed_at": workflow.get("completed_at")
                }
            }

        except Exception as e:
            logger.error(f"Error getting workflow status: {e}")
            return {
                "success": False,
                "error": "DATABASE_ERROR",
                "message": f"Failed to get workflow status: {str(e)}"
            }


    async def list_workflows(
        self,
        user_id: int,
        status: Optional[str] = None,
        limit: int = 20
    ) -> Dict[str, Any]:
        """
        List workflows for user.

        Args:
            user_id: User ID
            status: Filter by status (optional)
            limit: Max results

        Returns:
            Dict with workflow list
        """
        try:
            from utils.DbManager import DbManager
            import logging

            logger = logging.getLogger(__name__)
            db = DbManager()

            if status:
                query = """
                    SELECT workflow_id, topic, stages, current_stage, completed_stages,
                        status, started_at, completed_at
                    FROM workflows
                    WHERE user_id = %s AND status = %s
                    ORDER BY created_at DESC
                    LIMIT %s
                """
                results = db.execute_query(query, (user_id, status, limit))
            else:
                query = """
                    SELECT workflow_id, topic, stages, current_stage, completed_stages,
                        status, started_at, completed_at
                    FROM workflows
                    WHERE user_id = %s
                    ORDER BY created_at DESC
                    LIMIT %s
                """
                results = db.execute_query(query, (user_id, limit))

            workflows = []
            for row in results:
                # optional debug to see incoming types during development
                logger.debug(
                    "Row types: stages=%s completed_stages=%s",
                    type(row.get("stages")), type(row.get("completed_stages"))
                )

                workflows.append({
                    "workflow_id": row.get("workflow_id"),
                    "topic": row.get("topic"),
                    "stages": self._parse_json_field(row.get("stages"), []),
                    "current_stage": row.get("current_stage"),
                    "completed_stages": self._parse_json_field(row.get("completed_stages"), []),
                    "status": row.get("status"),
                    "started_at": row.get("started_at"),
                    "completed_at": row.get("completed_at")
                })

            return {
                "success": True,
                "workflows": workflows,
                "total": len(workflows)
            }

        except Exception as e:
            logger.error(f"Error listing workflows: {e}")
            return {
                "success": False,
                "error": "DATABASE_ERROR",
                "message": f"Failed to list workflows: {str(e)}"
            }


    async def retry_workflow(
        self,
        workflow_id: str,
        user_id: int,
        stages: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Retry a failed workflow or specific stages.

        Args:
            workflow_id: Workflow ID to retry
            user_id: User ID
            stages: Specific stages to retry (default: failed stages)

        Returns:
            Dict with retry results
        """
        logger.info(f"Retrying workflow {workflow_id}")

        try:
            # Get original workflow
            status_result = await self.get_workflow_status(workflow_id, user_id)

            if not status_result.get("success"):
                return status_result

            original_workflow = status_result.get("workflow")

            # Determine which stages to retry
            if stages is None:
                stages = original_workflow.get("failed_stages", [])

            if not stages:
                return {
                    "success": False,
                    "error": "NO_FAILED_STAGES",
                    "message": "No failed stages to retry"
                }

            # Build options from original results
            options = {}

            # If retrying writing, use original research_id
            if "writing" in stages and "research" in original_workflow.get("results", {}):
                research_id = original_workflow["results"]["research"].get("research_id")
                options["writing_options"] = {"research_id": research_id}

            # If retrying publishing, use original content_id
            if "publishing" in stages and "writing" in original_workflow.get("results", {}):
                content_id = original_workflow["results"]["writing"].get("content_id")
                # Publishing options would need to be stored in original workflow

            # Execute pipeline with retry stages
            return await self.execute_pipeline(
                user_id=user_id,
                topic=original_workflow.get("topic"),
                stages=stages,
                options=options
            )

        except Exception as e:
            logger.error(f"Error retrying workflow: {e}")
            return {
                "success": False,
                "error": "RETRY_ERROR",
                "message": f"Failed to retry workflow: {str(e)}"
            }

    async def _is_cancelled(self, workflow_id: str) -> bool:
        """
        Check if workflow cancellation has been requested.

        Args:
            workflow_id: Workflow ID to check

        Returns:
            True if cancellation requested, False otherwise
        """
        try:
            from utils.RedisManager import RedisManager

            redis_manager = RedisManager()
            cancellation_key = f"workflow:cancel:{workflow_id}"

            # Check if cancellation flag exists in Redis
            cancelled = redis_manager.get_value(cancellation_key)

            return cancelled == "true"

        except Exception as e:
            logger.error(f"Error checking cancellation status: {e}")
            return False
