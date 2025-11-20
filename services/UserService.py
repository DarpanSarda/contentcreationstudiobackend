"""
A Generalized User Service Manager
"""

import logging
from psycopg2 import errors as pg_errors
from utils.DbManager import DbManager

logger = logging.getLogger(__name__)

class UserService():
    def __init__(self):
        self.db = DbManager()
    
    def create_new_user(self, email, password, username):
        """
        Create a new user with proper error handling.

        Args:
            email: User's email address
            password: User's password (should be hashed before passing)
            username: User's username

        Returns:
            dict: Success status and message, or user data

        Raises:
            Exception: Re-raises any unexpected exceptions after logging
        """
        try:
            with self.db.get_connection() as conn:
                with self.db.get_cursor(connection=conn) as cursor:
                    cursor.execute(
                        "INSERT INTO users (email, password, username) VALUES (%s, %s, %s)",
                        (email, password, username)
                    )
                    conn.commit()

            logger.info(f"Successfully created user: {username}")
            return {"success": True, "message": "User created successfully"}

        except pg_errors.UniqueViolation as e:
            logger.warning(f"Duplicate user creation attempt: {username} or {email}")
            return {
                "success": False,
                "message": "User with this email or username already exists",
                "error": "DUPLICATE_USER"
            }

        except pg_errors.NotNullViolation as e:
            logger.error(f"Missing required field in user creation: {e}")
            return {
                "success": False,
                "message": "Missing required fields",
                "error": "MISSING_FIELDS"
            }

        except pg_errors.DatabaseError as e:
            logger.error(f"Database error during user creation: {e}")
            return {
                "success": False,
                "message": "Database error occurred",
                "error": "DATABASE_ERROR"
            }

        except Exception as e:
            logger.error(f"Unexpected error during user creation: {e}")
            raise
    
    def get_user_by_email(self, email):
        """
        Get a user by email address with proper error handling.

        Args:
            email: User's email address

        Returns:
            dict: User data if found, None if not found, or error dict on failure
        """
        try:
            with self.db.get_connection() as conn:
                with self.db.get_cursor(connection=conn) as cursor:
                    cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
                    user = cursor.fetchone()

                    if user:
                        logger.info(f"User found: {email}")
                        return user
                    else:
                        logger.info(f"User not found: {email}")
                        return None

        except pg_errors.DatabaseError as e:
            logger.error(f"Database error while fetching user by email: {e}")
            return {
                "success": False,
                "message": "Database error occurred",
                "error": "DATABASE_ERROR"
            }

        except Exception as e:
            logger.error(f"Unexpected error while fetching user: {e}")
            raise

    def get_user_by_id(self, user_id):
        """
        Get a user by user ID with proper error handling.

        Args:
            user_id: User's ID

        Returns:
            dict: User data if found, None if not found, or error dict on failure
        """
        try:
            with self.db.get_connection() as conn:
                with self.db.get_cursor(connection=conn) as cursor:
                    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
                    user = cursor.fetchone()

                    if user:
                        logger.info(f"User found with ID: {user_id}")
                        return user
                    else:
                        logger.info(f"User not found with ID: {user_id}")
                        return None

        except pg_errors.DatabaseError as e:
            logger.error(f"Database error while fetching user by ID: {e}")
            return {
                "success": False,
                "message": "Database error occurred",
                "error": "DATABASE_ERROR"
            }

        except Exception as e:
            logger.error(f"Unexpected error while fetching user by ID: {e}")
            raise

    def update_user_by_email(self, email, data):
        """
        Update user information by email with proper error handling.

        Args:
            email: User's email address
            data: Dictionary of fields to update (e.g., {'username': 'newname', 'password': 'newhash'})

        Returns:
            dict: Success status and message, or error information
        """
        if not data:
            return {
                "success": False,
                "message": "No data provided for update",
                "error": "EMPTY_DATA"
            }

        try:
            # Build the SET clause dynamically with proper parameterization
            set_clause = ", ".join([f"{key} = %s" for key in data.keys()])
            values = list(data.values()) + [email]

            query = f"UPDATE users SET {set_clause} WHERE email = %s"

            with self.db.get_connection() as conn:
                with self.db.get_cursor(connection=conn) as cursor:
                    cursor.execute(query, values)
                    rows_affected = cursor.rowcount
                    conn.commit()

            if rows_affected == 0:
                logger.warning(f"No user found to update with email: {email}")
                return {
                    "success": False,
                    "message": "User not found",
                    "error": "USER_NOT_FOUND"
                }

            logger.info(f"Successfully updated user: {email}")
            return {
                "success": True,
                "message": "User updated successfully",
                "rows_affected": rows_affected
            }

        except pg_errors.UniqueViolation as e:
            logger.warning(f"Duplicate value in update for user {email}: {e}")
            return {
                "success": False,
                "message": "Update would create duplicate entry",
                "error": "DUPLICATE_VALUE"
            }

        except pg_errors.UndefinedColumn as e:
            logger.error(f"Invalid column in update data: {e}")
            return {
                "success": False,
                "message": "Invalid field in update data",
                "error": "INVALID_FIELD"
            }

        except pg_errors.DatabaseError as e:
            logger.error(f"Database error during user update: {e}")
            return {
                "success": False,
                "message": "Database error occurred",
                "error": "DATABASE_ERROR"
            }

        except Exception as e:
            logger.error(f"Unexpected error during user update: {e}")
            raise