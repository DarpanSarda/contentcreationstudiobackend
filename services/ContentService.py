"""
Content Service Manager - CRUD operations for content
"""

import logging
from psycopg2 import errors as pg_errors
from utils.DbManager import DbManager

logger = logging.getLogger(__name__)

class ContentService:
    def __init__(self):
        self.db = DbManager()

    def create_content(self, user_id: int, content_data: dict):
        """
        Create new content.

        Args:
            user_id: ID of the user creating the content
            content_data: Dictionary with keys: title, body, status, content_type

        Returns:
            dict: Success status and created content
        """
        try:
            title = content_data.get("title")
            body = content_data.get("body", "")
            status = content_data.get("status", "draft")
            content_type = content_data.get("content_type", "article")

            query = """
                INSERT INTO content (user_id, title, body, status, content_type)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING *
            """

            with self.db.get_connection() as conn:
                with self.db.get_cursor(connection=conn) as cursor:
                    cursor.execute(query, (user_id, title, body, status, content_type))
                    conn.commit()
                    result = cursor.fetchone()

            logger.info(f"Content created: {result.get('id')} by user {user_id}")
            return {"success": True, "content": result}

        except pg_errors.NotNullViolation as e:
            logger.error(f"Missing required field: {e}")
            return {
                "success": False,
                "error": "MISSING_FIELDS",
                "message": "Title is required"
            }

        except Exception as e:
            logger.error(f"Error creating content: {e}")
            raise

    def get_content_by_id(self, content_id: int):
        """
        Get content by ID.

        Args:
            content_id: Content ID

        Returns:
            dict: Content data or None
        """
        try:
            query = "SELECT * FROM content WHERE id = %s"

            with self.db.get_connection() as conn:
                with self.db.get_cursor(connection=conn) as cursor:
                    cursor.execute(query, (content_id,))
                    return cursor.fetchone()

        except Exception as e:
            logger.error(f"Error fetching content {content_id}: {e}")
            raise

    def get_content_by_user(self, user_id: int, limit: int = 50, offset: int = 0):
        """
        Get all content by user ID with pagination.

        Args:
            user_id: User ID
            limit: Number of items to return
            offset: Number of items to skip

        Returns:
            list: List of content items
        """
        try:
            query = """
                SELECT * FROM content
                WHERE user_id = %s
                ORDER BY created_at DESC
                LIMIT %s OFFSET %s
            """

            with self.db.get_connection() as conn:
                with self.db.get_cursor(connection=conn) as cursor:
                    cursor.execute(query, (user_id, limit, offset))
                    return cursor.fetchall()

        except Exception as e:
            logger.error(f"Error fetching content for user {user_id}: {e}")
            raise

    def get_all_content(self, limit: int = 50, offset: int = 0, filters: dict = None):
        """
        Get all content with optional filters and pagination.

        Args:
            limit: Number of items to return
            offset: Number of items to skip
            filters: Optional filters (status, content_type, user_id)

        Returns:
            list: List of content items
        """
        try:
            query = "SELECT * FROM content WHERE 1=1"
            params = []

            if filters:
                if filters.get("status"):
                    query += " AND status = %s"
                    params.append(filters["status"])

                if filters.get("content_type"):
                    query += " AND content_type = %s"
                    params.append(filters["content_type"])

                if filters.get("user_id"):
                    query += " AND user_id = %s"
                    params.append(filters["user_id"])

            query += " ORDER BY created_at DESC LIMIT %s OFFSET %s"
            params.extend([limit, offset])

            with self.db.get_connection() as conn:
                with self.db.get_cursor(connection=conn) as cursor:
                    cursor.execute(query, params)
                    return cursor.fetchall()

        except Exception as e:
            logger.error(f"Error fetching all content: {e}")
            raise

    def update_content(self, content_id: int, user_id: int, update_data: dict):
        """
        Update content.

        Args:
            content_id: Content ID
            user_id: User ID (for ownership verification)
            update_data: Dictionary of fields to update

        Returns:
            dict: Success status and updated content
        """
        try:
            if not update_data:
                return {
                    "success": False,
                    "error": "EMPTY_DATA",
                    "message": "No data provided"
                }

            # First verify ownership
            existing = self.get_content_by_id(content_id)
            if not existing:
                return {
                    "success": False,
                    "error": "NOT_FOUND",
                    "message": "Content not found"
                }

            if existing.get("user_id") != user_id:
                return {
                    "success": False,
                    "error": "FORBIDDEN",
                    "message": "You don't have permission to update this content"
                }

            # Build update query
            set_clause = ", ".join([f"{key} = %s" for key in update_data.keys()])
            values = list(update_data.values()) + [content_id]

            query = f"UPDATE content SET {set_clause}, updated_at = NOW() WHERE id = %s RETURNING *"

            with self.db.get_connection() as conn:
                with self.db.get_cursor(connection=conn) as cursor:
                    cursor.execute(query, values)
                    conn.commit()
                    result = cursor.fetchone()

            logger.info(f"Content {content_id} updated by user {user_id}")
            return {"success": True, "content": result}

        except pg_errors.UndefinedColumn as e:
            logger.error(f"Invalid column in update: {e}")
            return {
                "success": False,
                "error": "INVALID_FIELD",
                "message": "Invalid field in update data"
            }

        except Exception as e:
            logger.error(f"Error updating content {content_id}: {e}")
            raise

    def delete_content(self, content_id: int, user_id: int):
        """
        Delete content.

        Args:
            content_id: Content ID
            user_id: User ID (for ownership verification)

        Returns:
            dict: Success status
        """
        try:
            # First verify ownership
            existing = self.get_content_by_id(content_id)
            if not existing:
                return {
                    "success": False,
                    "error": "NOT_FOUND",
                    "message": "Content not found"
                }

            if existing.get("user_id") != user_id:
                return {
                    "success": False,
                    "error": "FORBIDDEN",
                    "message": "You don't have permission to delete this content"
                }

            query = "DELETE FROM content WHERE id = %s"

            with self.db.get_connection() as conn:
                with self.db.get_cursor(connection=conn) as cursor:
                    cursor.execute(query, (content_id,))
                    conn.commit()
                    rows_affected = cursor.rowcount

            if rows_affected == 0:
                return {
                    "success": False,
                    "error": "NOT_FOUND",
                    "message": "Content not found"
                }

            logger.info(f"Content {content_id} deleted by user {user_id}")
            return {"success": True, "message": "Content deleted successfully"}

        except Exception as e:
            logger.error(f"Error deleting content {content_id}: {e}")
            raise

    def search_content(self, query: str, user_id: int = None, limit: int = 50):
        """
        Search content by title or body.

        Args:
            query: Search query
            user_id: Optional user ID to filter by
            limit: Number of results

        Returns:
            list: List of matching content
        """
        try:
            search_query = """
                SELECT * FROM content
                WHERE (title ILIKE %s OR body ILIKE %s)
            """
            params = [f"%{query}%", f"%{query}%"]

            if user_id:
                search_query += " AND user_id = %s"
                params.append(user_id)

            search_query += " ORDER BY created_at DESC LIMIT %s"
            params.append(limit)

            with self.db.get_connection() as conn:
                with self.db.get_cursor(connection=conn) as cursor:
                    cursor.execute(search_query, params)
                    return cursor.fetchall()

        except Exception as e:
            logger.error(f"Error searching content: {e}")
            raise

    def get_content_count(self, user_id: int = None, filters: dict = None):
        """
        Get total count of content items.

        Args:
            user_id: Optional user ID to filter by
            filters: Optional filters (status, content_type)

        Returns:
            int: Total count
        """
        try:
            query = "SELECT COUNT(*) as count FROM content WHERE 1=1"
            params = []

            if user_id:
                query += " AND user_id = %s"
                params.append(user_id)

            if filters:
                if filters.get("status"):
                    query += " AND status = %s"
                    params.append(filters["status"])

                if filters.get("content_type"):
                    query += " AND content_type = %s"
                    params.append(filters["content_type"])

            with self.db.get_connection() as conn:
                with self.db.get_cursor(connection=conn) as cursor:
                    cursor.execute(query, params)
                    result = cursor.fetchone()
                    return result.get("count", 0) if result else 0

        except Exception as e:
            logger.error(f"Error counting content: {e}")
            raise

    def get_content_stats(self, user_id: int):
        """
        Get content statistics for dashboard.
        
        Returns:
            dict: Statistics (total, drafts, published, scheduled)
        """
        try:
            query = """
                SELECT 
                    COUNT(*) as total,
                    COUNT(*) FILTER (WHERE status = 'draft') as drafts,
                    COUNT(*) FILTER (WHERE status = 'published') as published,
                    COUNT(*) FILTER (WHERE status = 'scheduled') as scheduled
                FROM content
                WHERE user_id = %s
            """
            
            with self.db.get_connection() as conn:
                with self.db.get_cursor(connection=conn) as cursor:
                    cursor.execute(query, (user_id,))
                    result = cursor.fetchone()
                    
                    return {
                        "total": result.get("total", 0),
                        "drafts": result.get("drafts", 0),
                        "published": result.get("published", 0),
                        "scheduled": result.get("scheduled", 0)
                    }
        
        except Exception as e:
            logger.error(f"Error getting content stats: {e}")
            raise

    def link_research(self, content_id: int, research_id: str):
        """
        Link research to content.
        
        Args:
            content_id: Content ID
            research_id: Research ID to link
            
        Returns:
            dict: Success status
        """
        try:
            query = """
                UPDATE content 
                SET research_id = %s, updated_at = NOW()
                WHERE id = %s
                RETURNING *
            """
            
            with self.db.get_connection() as conn:
                with self.db.get_cursor(connection=conn) as cursor:
                    cursor.execute(query, (research_id, content_id))
                    conn.commit()
                    result = cursor.fetchone()
            
            if not result:
                return {
                    "success": False,
                    "error": "NOT_FOUND",
                    "message": "Content not found"
                }
            
            logger.info(f"Research {research_id} linked to content {content_id}")
            return {"success": True, "content": result}
        
        except Exception as e:
            logger.error(f"Error linking research: {e}")
            raise