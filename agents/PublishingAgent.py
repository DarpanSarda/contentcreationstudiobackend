"""
Publishing Agent for multi-platform content publishing
"""

import logging
import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from services.ContentService import ContentService
from services.WordpressClient import WordPressClient
from utils.DbManager import DbManager

logger = logging.getLogger(__name__)


class PublishingAgent:
    """
    Multi-platform content publishing agent.

    Features:
    - WordPress publishing
    - Platform-specific content formatting
    - Credential management
    - Publishing history tracking
    - Error handling and retry logic
    """

    def __init__(self):
        self.content_service = ContentService()
        # self.wordpress_client = WordPressClient()
        self.db_manager = DbManager()

        # Supported platforms
        self.supported_platforms = [
            "wordpress",
            # Future: "twitter", "medium", "linkedin", "facebook"
        ]

    async def publish(
        self,
        content_id: int,
        user_id: int,
        platforms: List[str],
        settings: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Main publishing function - publishes content to multiple platforms.

        Args:
            content_id: Content ID to publish
            user_id: User ID
            platforms: List of platforms to publish to (e.g., ["wordpress", "medium"])
            settings: Optional platform-specific settings

        Returns:
            Dict with success status and publishing results
        """
        try:
            logger.info(f"Starting publish for content {content_id} to platforms: {platforms}")

            # Step 1: Validate platforms
            invalid_platforms = [p for p in platforms if p not in self.supported_platforms]
            if invalid_platforms:
                return {
                    "success": False,
                    "error": "INVALID_PLATFORM",
                    "message": f"Unsupported platforms: {', '.join(invalid_platforms)}"
                }

            # Step 2: Get content from database
            content_result = await self._get_content(content_id, user_id)
            if not content_result.get("success"):
                return content_result

            content_data = content_result.get("content")

            # Step 3: Get platform credentials for all platforms
            credentials_result = await self._get_all_credentials(user_id, platforms)
            if not credentials_result.get("success"):
                return credentials_result

            credentials = credentials_result.get("credentials")

            # Step 4: Publish to each platform
            results = {}
            for platform in platforms:
                logger.info(f"Publishing to {platform}...")

                # Get platform credentials
                platform_creds = credentials.get(platform)
                if not platform_creds:
                    results[platform] = {
                        "success": False,
                        "error": "NO_CREDENTIALS",
                        "message": f"No credentials found for {platform}"
                    }
                    continue

                # Format content for platform
                formatted_content = await self._format_for_platform(
                    content_data,
                    platform
                )

                # Get platform-specific settings
                platform_settings = settings.get(platform, {}) if settings else {}

                # Publish
                publish_result = await self._publish_to_platform(
                    platform,
                    formatted_content,
                    platform_settings,
                    platform_creds
                )

                results[platform] = publish_result

                if publish_result.get("success"):
                    logger.info(f"Successfully published to {platform}: {publish_result.get('url')}")
                else:
                    logger.error(f"Failed to publish to {platform}: {publish_result.get('message')}")

            # Step 5: Save publishing results to database
            await self._save_publishing_history(content_id, user_id, results)

            # Check overall success
            successful_platforms = [p for p, r in results.items() if r.get("success")]
            failed_platforms = [p for p, r in results.items() if not r.get("success")]

            logger.info(f"Publishing completed: {len(successful_platforms)} succeeded, {len(failed_platforms)} failed")

            return {
                "success": len(successful_platforms) > 0,
                "results": results,
                "summary": {
                    "total": len(platforms),
                    "successful": len(successful_platforms),
                    "failed": len(failed_platforms),
                    "successful_platforms": successful_platforms,
                    "failed_platforms": failed_platforms
                }
            }

        except Exception as e:
            logger.error(f"Error in publish: {e}")
            return {
                "success": False,
                "error": "PUBLISHING_ERROR",
                "message": f"Failed to publish content: {str(e)}"
            }

    async def _get_content(self, content_id: int, user_id: int) -> Dict[str, Any]:
        """
        Get content from database with ownership verification.

        Args:
            content_id: Content ID
            user_id: User ID

        Returns:
            Dict with content data
        """
        try:
            content = self.content_service.get_content_by_id(content_id)

            if not content:
                return {
                    "success": False,
                    "error": "NOT_FOUND",
                    "message": "Content not found"
                }

            # Verify ownership
            if content.get("user_id") != user_id:
                return {
                    "success": False,
                    "error": "FORBIDDEN",
                    "message": "Access denied to this content"
                }

            # Parse content data
            try:
                if isinstance(content.get("body"), str):
                    content_body = json.loads(content.get("body", "{}"))
                else:
                    content_body = content.get("body", {})
            except json.JSONDecodeError:
                content_body = {"content": content.get("body", "")}

            return {
                "success": True,
                "content": {
                    "id": content_id,
                    "title": content.get("title"),
                    "content": content_body.get("content", ""),
                    "content_type": content.get("content_type"),
                    "body": content_body,
                    "metadata": content.get("metadata", {})
                }
            }

        except Exception as e:
            logger.error(f"Error getting content: {e}")
            return {
                "success": False,
                "error": "DATABASE_ERROR",
                "message": f"Failed to retrieve content: {str(e)}"
            }

    async def _get_all_credentials(
        self,
        user_id: int,
        platforms: List[str]
    ) -> Dict[str, Any]:
        """
        Get credentials for all requested platforms.

        Args:
            user_id: User ID
            platforms: List of platform names

        Returns:
            Dict with credentials for each platform
        """
        try:
            credentials = {}

            for platform in platforms:
                creds = await self._get_platform_credentials(user_id, platform)
                if creds:
                    credentials[platform] = creds

            return {
                "success": True,
                "credentials": credentials
            }

        except Exception as e:
            logger.error(f"Error getting credentials: {e}")
            return {
                "success": False,
                "error": "CREDENTIALS_ERROR",
                "message": f"Failed to retrieve credentials: {str(e)}"
            }

    async def _get_platform_credentials(
        self,
        user_id: int,
        platform: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get user's platform credentials from database.

        Args:
            user_id: User ID
            platform: Platform name

        Returns:
            Credentials dict or None
        """
        try:
            query = """
                SELECT credentials, settings
                FROM platform_connections
                WHERE user_id = %s AND platform = %s AND is_active = TRUE
            """

            result = self.db_manager.execute_query(query, (user_id, platform))

            if not result:
                logger.warning(f"No credentials found for user {user_id} on {platform}")
                return None

            creds_data = result[0]

            # Parse JSON credentials - handle both string and dict
            credentials_raw = creds_data.get("credentials")
            if isinstance(credentials_raw, str):
                credentials = json.loads(credentials_raw)
            elif isinstance(credentials_raw, dict):
                credentials = credentials_raw
            else:
                logger.error(f"Invalid credentials format: {type(credentials_raw)}")
                return None

            # Parse settings - handle both string and dict
            settings_raw = creds_data.get("settings")
            if settings_raw:
                if isinstance(settings_raw, str):
                    settings = json.loads(settings_raw)
                elif isinstance(settings_raw, dict):
                    settings = settings_raw
                else:
                    settings = {}
            else:
                settings = {}

            return {
                **credentials,
                "settings": settings
            }

        except json.JSONDecodeError as e:
            logger.error(f"Error parsing {platform} credentials JSON: {e}")
            return None
        except Exception as e:
            logger.error(f"Error getting {platform} credentials: {e}")
            return None

    async def _publish_to_platform(
        self,
        platform: str,
        content: Dict[str, Any],
        settings: Dict[str, Any],
        credentials: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Publish to a specific platform.

        Args:
            platform: Platform name
            content: Formatted content
            settings: Platform settings
            credentials: Platform credentials

        Returns:
            Publishing result
        """
        try:
            if platform == "wordpress":
                return await self._publish_to_wordpress(content, settings, credentials)
            # Future platforms:
            # elif platform == "twitter":
            #     return await self._publish_to_twitter(content, settings, credentials)
            # elif platform == "medium":
            #     return await self._publish_to_medium(content, settings, credentials)
            else:
                return {
                    "success": False,
                    "error": "NOT_IMPLEMENTED",
                    "message": f"Publishing to {platform} not yet implemented"
                }

        except Exception as e:
            logger.error(f"Error publishing to {platform}: {e}")
            return {
                "success": False,
                "error": "PUBLISH_FAILED",
                "message": f"Failed to publish to {platform}: {str(e)}"
            }

    def _get_wordpress_client(self, credentials: Dict[str, Any]) -> WordPressClient:
        """
        Create WordPress client instance with user credentials.
        
        Args:
            credentials: Dict with site_url, username, app_password
            
        Returns:
            WordPressClient instance
        """
        return WordPressClient(
            site_url=credentials.get("site_url"),
            username=credentials.get("username"),
            app_password=credentials.get("app_password")
        )

    async def _publish_to_wordpress(
        self,
        content: Dict[str, Any],
        settings: Dict[str, Any],
        credentials: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Publish content to WordPress."""
        try:
            logger.info(f"Publishing content to WordPress...")

            # Create WordPress client with credentials
            wp_client = self._get_wordpress_client(credentials)
            
            # Test connection
            if not wp_client.test_connection():
                return {
                    "success": False,
                    "error": "CONNECTION_FAILED",
                    "message": "Failed to connect to WordPress site"
                }

            # Extract content data (content is already formatted from _format_for_platform)
            title = content.get("title", "Untitled")
            body = content.get("content", "")
            
            # If body is empty, try getting from body field
            if not body:
                body_data = content.get("body", {})
                if isinstance(body_data, dict):
                    body = body_data.get("content", "")
                else:
                    body = str(body_data)

            # Prepare post settings
            status = settings.get("status", "draft")
            categories = settings.get("categories", [])
            tags = settings.get("tags", [])

            # Create post
            result = wp_client.create_post(
                title=title,
                content=body,
                status=status,
                categories=categories,
                tags=tags
            )

            if result.get("success"):
                logger.info(f"WordPress post created: {result.get('url')}")

                return {
                    "success": True,
                    "post_id": result.get("post_id"),
                    "url": result.get("url"),
                    "status": result.get("status"),
                    "published_at": datetime.now().isoformat()
                }
            else:
                return {
                    "success": False,
                    "error": result.get("error"),
                    "message": result.get("message")
                }

        except Exception as e:
            logger.error(f"Error publishing to WordPress: {e}")
            return {
                "success": False,
                "error": "PUBLISHING_ERROR",
                "message": str(e)
            }

    async def _publish_to_twitter(
        self,
        content: Dict[str, Any],
        settings: Dict[str, Any],
        credentials: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Publish content to Twitter (X).

        Args:
            content: Content to publish
            settings: Twitter settings
            credentials: Twitter API credentials

        Returns:
            Publishing result
        """
        return {
            "success": False,
            "error": "NOT_IMPLEMENTED",
            "message": "Twitter publishing not yet implemented"
        }

    async def _publish_to_medium(
        self,
        content: Dict[str, Any],
        settings: Dict[str, Any],
        credentials: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Publish content to Medium.

        Args:
            content: Content to publish
            settings: Medium settings
            credentials: Medium API credentials

        Returns:
            Publishing result
        """
        return {
            "success": False,
            "error": "NOT_IMPLEMENTED",
            "message": "Medium publishing not yet implemented"
        }

    async def _format_for_platform(
        self,
        content: Dict[str, Any],
        platform: str
    ) -> Dict[str, Any]:
        """
        Format content for specific platform.

        Args:
            content: Original content
            platform: Target platform

        Returns:
            Formatted content
        """
        try:
            formatted = content.copy()

            if platform == "wordpress":
                # WordPress supports full HTML/Markdown
                # Keep content as-is
                pass

            elif platform == "twitter":
                # Twitter has character limit
                # Truncate content to first paragraph or 280 chars
                full_content = content.get("content", "")
                if len(full_content) > 280:
                    formatted["content"] = full_content[:277] + "..."
                    formatted["thread"] = self._split_into_tweets(full_content)

            elif platform == "medium":
                # Medium supports rich formatting
                # Convert to Medium's markdown format
                pass

            return formatted

        except Exception as e:
            logger.error(f"Error formatting content for {platform}: {e}")
            return content

    def _split_into_tweets(self, text: str, max_length: int = 280) -> List[str]:
        """
        Split long text into tweet-sized chunks.

        Args:
            text: Full text
            max_length: Max characters per tweet

        Returns:
            List of tweet strings
        """
        words = text.split()
        tweets = []
        current_tweet = ""

        for word in words:
            if len(current_tweet) + len(word) + 1 <= max_length:
                current_tweet += (word + " ")
            else:
                if current_tweet:
                    tweets.append(current_tweet.strip())
                current_tweet = word + " "

        if current_tweet:
            tweets.append(current_tweet.strip())

        # Add numbering
        if len(tweets) > 1:
            tweets = [f"{i+1}/{len(tweets)} {tweet}" for i, tweet in enumerate(tweets)]

        return tweets

    async def _save_publishing_history(
        self,
        content_id: int,
        user_id: int,
        results: Dict[str, Any]
    ) -> bool:
        """
        Save publishing results to database.

        Args:
            content_id: Content ID
            user_id: User ID
            results: Publishing results for each platform

        Returns:
            True if saved successfully
        """
        try:
            for platform, result in results.items():
                query = """
                    INSERT INTO publishing_history
                    (user_id, content_id, platform, status, url, published_at, error_message, metadata)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """

                status = "success" if result.get("success") else "failed"
                url = result.get("url")
                published_at = result.get("published_at") if result.get("success") else None
                error_message = result.get("message") if not result.get("success") else None

                metadata = {
                    "post_id": result.get("post_id"),
                    "error": result.get("error")
                }

                # CHANGED: Use execute_update instead of execute_query
                self.db_manager.execute_update(
                    query,
                    (
                        user_id,
                        content_id,
                        platform,
                        status,
                        url,
                        published_at,
                        error_message,
                        json.dumps(metadata)
                    )
                )

            logger.info(f"Saved publishing history for content {content_id}")
            return True

        except Exception as e:
            logger.error(f"Error saving publishing history: {e}")
            return False

    async def get_publishing_history(
        self,
        user_id: int,
        content_id: Optional[int] = None,
        limit: int = 20
    ) -> Dict[str, Any]:
        """
        Get publishing history for user.

        Args:
            user_id: User ID
            content_id: Optional content ID to filter
            limit: Max results

        Returns:
            Dict with publishing history
        """
        try:
            if content_id:
                query = """
                    SELECT ph.*, c.title as content_title
                    FROM publishing_history ph
                    LEFT JOIN content c ON ph.content_id = c.id
                    WHERE ph.user_id = %s AND ph.content_id = %s
                    ORDER BY ph.published_at DESC
                    LIMIT %s
                """
                params = (user_id, content_id, limit)
            else:
                query = """
                    SELECT ph.*, c.title as content_title
                    FROM publishing_history ph
                    LEFT JOIN content c ON ph.content_id = c.id
                    WHERE ph.user_id = %s
                    ORDER BY ph.published_at DESC
                    LIMIT %s
                """
                params = (user_id, limit)

            results = self.db_manager.execute_query(query, params)

            history = []
            for row in results:
                history.append({
                    "id": row.get("id"),
                    "content_id": row.get("content_id"),
                    "content_title": row.get("content_title"),
                    "platform": row.get("platform"),
                    "status": row.get("status"),
                    "url": row.get("url"),
                    "published_at": row.get("published_at"),
                    "error_message": row.get("error_message")
                })

            return {
                "success": True,
                "history": history,
                "total": len(history)
            }

        except Exception as e:
            logger.error(f"Error getting publishing history: {e}")
            return {
                "success": False,
                "error": "DATABASE_ERROR",
                "message": f"Failed to get history: {str(e)}"
            }

    def get_supported_platforms(self) -> List[str]:
        """Get list of supported publishing platforms."""
        return self.supported_platforms
