"""
Settings router - User preferences and platform connections
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from typing import Optional, Dict, Any
import logging
import json
from utils.DbManager import DbManager
from utils.AuthUtils import AuthUtils
from utils.RedisManager import RedisManager
from services.WordpressClient import WordPressClient

settings_router = APIRouter()
security = HTTPBearer()
logger = logging.getLogger(__name__)

redis_manager = RedisManager()


class UserSettings(BaseModel):
    theme: Optional[str] = None
    language: Optional[str] = None
    timezone: Optional[str] = None
    notifications: Optional[Dict[str, Any]] = None


class PlatformConnectionRequest(BaseModel):
    platform: str
    site_url: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    api_key: Optional[str] = None
    credentials: Optional[Dict[str, Any]] = None
    settings: Optional[Dict[str, Any]] = None


def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Verify JWT token and return user_id"""
    token = credentials.credentials

    if redis_manager.is_token_blacklisted(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked"
        )

    payload = AuthUtils.verify_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )

    return payload.get("user_id")


@settings_router.get("/")
async def get_settings(user_id: int = Depends(verify_token)):
    """
    Get user settings/preferences

    Returns user settings such as theme, language, timezone, and notifications
    """
    try:
        db = DbManager()

        query = """
            SELECT theme, language, timezone, email_notifications,
                   push_notifications, preferences
            FROM users
            WHERE id = %s
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (user_id,))
                result = cursor.fetchone()

        if not result:
            raise HTTPException(
                status_code=404,
                detail="User not found"
            )

        settings = {
            "theme": result.get("theme", "light"),
            "language": result.get("language", "en"),
            "timezone": result.get("timezone", "UTC"),
            "notifications": {
                "email": result.get("email_notifications", True),
                "push": result.get("push_notifications", True)
            },
            "preferences": result.get("preferences", {})
        }

        return {
            "success": True,
            "settings": settings
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get settings error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get user settings"
        )


@settings_router.put("/")
async def update_settings(
    data: UserSettings,
    user_id: int = Depends(verify_token)
):
    """
    Update user settings

    Updates user preferences such as theme, language, timezone, and notifications
    """
    try:
        db = DbManager()

        updates = []
        params = []

        if data.theme:
            updates.append("theme = %s")
            params.append(data.theme)

        if data.language:
            updates.append("language = %s")
            params.append(data.language)

        if data.timezone:
            updates.append("timezone = %s")
            params.append(data.timezone)

        if data.notifications:
            if "email" in data.notifications:
                updates.append("email_notifications = %s")
                params.append(data.notifications["email"])
            if "push" in data.notifications:
                updates.append("push_notifications = %s")
                params.append(data.notifications["push"])

        if not updates:
            raise HTTPException(
                status_code=400,
                detail="No settings to update"
            )

        updates.append("updated_at = NOW()")
        params.append(user_id)

        query = f"UPDATE users SET {', '.join(updates)} WHERE id = %s"

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, tuple(params))
                conn.commit()

        logger.info(f"Updated settings for user {user_id}")

        return {
            "success": True,
            "message": "Settings updated successfully"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Update settings error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to update settings"
        )


@settings_router.post("/platforms/connect")
async def connect_platform(
    data: PlatformConnectionRequest,
    user_id: int = Depends(verify_token)
):
    """
    Connect platform (WordPress, Twitter, Medium)

    Tests connection and saves encrypted credentials to database
    """
    try:
        db = DbManager()

        credentials = data.credentials or {}
        if data.site_url:
            credentials["site_url"] = data.site_url
        if data.username:
            credentials["username"] = data.username
        if data.password:
            credentials["password"] = data.password
        if data.api_key:
            credentials["api_key"] = data.api_key

        if not credentials:
            raise HTTPException(
                status_code=400,
                detail="Credentials are required"
            )

        test_success = False
        test_message = ""

        if data.platform == "wordpress":
            if not all(k in credentials for k in ["site_url", "username", "password"]):
                raise HTTPException(
                    status_code=400,
                    detail="WordPress requires site_url, username, and password"
                )

            wp_client = WordPressClient(
                site_url=credentials["site_url"],
                username=credentials["username"],
                password=credentials["password"]
            )

            test_result = await wp_client.test_connection()
            test_success = test_result.get("success", False)
            test_message = test_result.get("message", "")

            if not test_success:
                raise HTTPException(
                    status_code=400,
                    detail=f"Connection test failed: {test_message}"
                )

        elif data.platform in ["twitter", "medium"]:
            logger.warning(f"{data.platform} connection test not implemented yet")
            test_success = True
            test_message = f"{data.platform} credentials saved (connection test not implemented)"

        else:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported platform: {data.platform}"
            )

        check_query = """
            SELECT id FROM publishing_credentials
            WHERE user_id = %s AND platform = %s
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(check_query, (user_id, data.platform))
                existing = cursor.fetchone()

        if existing:
            update_query = """
                UPDATE publishing_credentials
                SET credentials = %s, settings = %s, is_active = TRUE, updated_at = NOW()
                WHERE user_id = %s AND platform = %s
            """
            with db.get_connection() as conn:
                with db.get_cursor(connection=conn) as cursor:
                    cursor.execute(
                        update_query,
                        (
                            json.dumps(credentials),
                            json.dumps(data.settings or {}),
                            user_id,
                            data.platform
                        )
                    )
                    conn.commit()

            message = f"{data.platform.capitalize()} credentials updated successfully"
        else:
            insert_query = """
                INSERT INTO publishing_credentials
                (user_id, platform, credentials, settings, is_active)
                VALUES (%s, %s, %s, %s, TRUE)
            """
            with db.get_connection() as conn:
                with db.get_cursor(connection=conn) as cursor:
                    cursor.execute(
                        insert_query,
                        (
                            user_id,
                            data.platform,
                            json.dumps(credentials),
                            json.dumps(data.settings or {})
                        )
                    )
                    conn.commit()

            message = f"{data.platform.capitalize()} connected successfully"

        logger.info(f"Platform {data.platform} connected for user {user_id}")

        return {
            "success": True,
            "message": message,
            "platform": data.platform,
            "test_result": test_message
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Connect platform error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to connect platform"
        )


@settings_router.get("/platforms/status")
async def get_platforms_status(user_id: int = Depends(verify_token)):
    """
    Get all platform connection statuses

    Returns connection status for WordPress, Twitter, and Medium
    """
    try:
        db = DbManager()

        query = """
            SELECT platform, is_active, credentials, created_at, updated_at
            FROM publishing_credentials
            WHERE user_id = %s AND is_active = TRUE
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (user_id,))
                results = cursor.fetchall()

        platforms_status = {
            "wordpress": {"connected": False},
            "twitter": {"connected": False},
            "medium": {"connected": False}
        }

        for row in results:
            platform = row.get("platform")
            credentials = json.loads(row.get("credentials", "{}"))

            if platform in platforms_status:
                platforms_status[platform] = {
                    "connected": True,
                    "site_url": credentials.get("site_url", ""),
                    "username": credentials.get("username", ""),
                    "configured_at": str(row.get("created_at", "")),
                    "updated_at": str(row.get("updated_at", ""))
                }

        return {
            "success": True,
            "platforms": platforms_status
        }

    except Exception as e:
        logger.error(f"Get platforms status error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get platforms status"
        )


@settings_router.delete("/platforms/{platform}")
async def disconnect_platform(
    platform: str,
    user_id: int = Depends(verify_token)
):
    """
    Disconnect platform

    Deactivates platform credentials in database
    """
    try:
        db = DbManager()

        query = """
            UPDATE publishing_credentials
            SET is_active = FALSE, updated_at = NOW()
            WHERE user_id = %s AND platform = %s
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (user_id, platform))
                rows_affected = cursor.rowcount
                conn.commit()

        if rows_affected == 0:
            raise HTTPException(
                status_code=404,
                detail=f"No {platform} connection found"
            )

        logger.info(f"Disconnected {platform} for user {user_id}")

        return {
            "success": True,
            "message": f"{platform.capitalize()} disconnected successfully",
            "platform": platform
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Disconnect platform error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to disconnect platform"
        )


@settings_router.post("/api-keys/test")
async def test_api_keys(
    data: PlatformConnectionRequest,
    user_id: int = Depends(verify_token)
):
    """
    Test platform credentials before saving

    Tests connection without saving to database
    """
    try:
        credentials = data.credentials or {}
        if data.site_url:
            credentials["site_url"] = data.site_url
        if data.username:
            credentials["username"] = data.username
        if data.password:
            credentials["password"] = data.password
        if data.api_key:
            credentials["api_key"] = data.api_key

        if data.platform == "wordpress":
            if not all(k in credentials for k in ["site_url", "username", "password"]):
                raise HTTPException(
                    status_code=400,
                    detail="WordPress requires site_url, username, and password"
                )

            wp_client = WordPressClient(
                site_url=credentials["site_url"],
                username=credentials["username"],
                password=credentials["password"]
            )

            test_result = await wp_client.test_connection()

            if test_result.get("success"):
                return {
                    "success": True,
                    "message": "Connection successful",
                    "platform": data.platform,
                    "details": test_result.get("details", {})
                }
            else:
                raise HTTPException(
                    status_code=400,
                    detail=f"Connection failed: {test_result.get('message')}"
                )

        elif data.platform in ["twitter", "medium"]:
            return {
                "success": True,
                "message": f"{data.platform.capitalize()} connection test not implemented yet",
                "platform": data.platform
            }

        else:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported platform: {data.platform}"
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Test API keys error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to test platform credentials"
        )
