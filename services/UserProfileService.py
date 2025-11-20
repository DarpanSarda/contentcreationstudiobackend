"""
User Profile Service
"""

import logging
from psycopg2 import errors as pg_errors
from utils.DbManager import DbManager

logger = logging.getLogger(__name__)


class UserProfileService:
    def __init__(self):
        self.db = DbManager()

    def create_profile(self, user_id: int, profile_data: dict):
        """Create a new user profile"""
        try:
            if profile_data:
                fields = ', '.join(profile_data.keys())
                placeholders = ', '.join(['%s'] * len(profile_data))
                values = list(profile_data.values())
                query = f"INSERT INTO user_profiles (user_id, {fields}) VALUES (%s, {placeholders}) RETURNING *"
                params = [user_id] + values
            else:
                # No additional fields, just insert user_id
                query = "INSERT INTO user_profiles (user_id) VALUES (%s) RETURNING *"
                params = [user_id]

            with self.db.get_connection() as conn:
                with self.db.get_cursor(connection=conn) as cursor:
                    cursor.execute(query, params)
                    conn.commit()
                    result = cursor.fetchone()

            logger.info(f"Profile created for user_id: {user_id}")
            return {"success": True, "profile": result}

        except pg_errors.UniqueViolation:
            return {"success": False, "error": "PROFILE_EXISTS"}
        except Exception as e:
            logger.error(f"Error creating profile: {e}")
            raise

    def get_profile_by_user_id(self, user_id: int):
        """Get user profile by user_id"""
        try:
            query = "SELECT * FROM user_profiles WHERE user_id = %s"

            with self.db.get_connection() as conn:
                with self.db.get_cursor(connection=conn) as cursor:
                    cursor.execute(query, (user_id,))
                    return cursor.fetchone()

        except Exception as e:
            logger.error(f"Error fetching profile: {e}")
            raise

    def update_profile(self, user_id: int, data: dict):
        """Update user profile"""
        try:
            if not data:
                return {"success": False, "error": "EMPTY_DATA"}

            set_clause = ", ".join([f"{key} = %s" for key in data.keys()])
            values = list(data.values()) + [user_id]

            query = f"UPDATE user_profiles SET {set_clause}, updated_at = NOW() WHERE user_id = %s RETURNING *"

            with self.db.get_connection() as conn:
                with self.db.get_cursor(connection=conn) as cursor:
                    cursor.execute(query, values)
                    conn.commit()
                    result = cursor.fetchone()

            if not result:
                return {"success": False, "error": "PROFILE_NOT_FOUND"}

            logger.info(f"Profile updated for user_id: {user_id}")
            return {"success": True, "profile": result}

        except Exception as e:
            logger.error(f"Error updating profile: {e}")
            raise

    def delete_profile(self, user_id: int):
        """Delete user profile"""
        try:
            query = "DELETE FROM user_profiles WHERE user_id = %s"

            with self.db.get_connection() as conn:
                with self.db.get_cursor(connection=conn) as cursor:
                    cursor.execute(query, (user_id,))
                    conn.commit()
                    rows_affected = cursor.rowcount

            if rows_affected == 0:
                return {"success": False, "error": "PROFILE_NOT_FOUND"}

            logger.info(f"Profile deleted for user_id: {user_id}")
            return {"success": True}

        except Exception as e:
            logger.error(f"Error deleting profile: {e}")
            raise
