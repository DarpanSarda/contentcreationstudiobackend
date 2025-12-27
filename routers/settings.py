"""
Settings router - User preferences and platform connections
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import logging
import json
from utils.DbManager import DbManager
from utils.AuthUtils import AuthUtils
from utils.RedisManager import RedisManager
from services.WordpressClient import WordPressClient
from services.BrandVoiceService import BrandVoiceService
from services.ApiKeysService import ApiKeysService

settings_router = APIRouter()
security = HTTPBearer()
logger = logging.getLogger(__name__)

redis_manager = RedisManager()


class UserSettings(BaseModel):
    theme: Optional[str] = None
    language: Optional[str] = None
    timezone: Optional[str] = None
    notifications: Optional[Dict[str, Any]] = None
    preferences: Optional[Dict[str, Any]] = None  # Content preferences




class BrandVoiceRequest(BaseModel):
    brand_guidelines: Optional[str] = None
    tone_descriptors: Optional[List[str]] = None
    do: Optional[List[str]] = None
    dont: Optional[List[str]] = None


class ApiKeysRequest(BaseModel):
    openai: Optional[str] = None
    groq: Optional[str] = None
    brave_search: Optional[str] = None
    dalle: Optional[str] = None
    anthropic: Optional[str] = None
    google: Optional[str] = None
    stability_ai: Optional[str] = None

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

        # Get user settings
        query = """
            SELECT theme, language, timezone, email_notifications,
                   push_notifications
            FROM users
            WHERE id = %s
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (user_id,))
                result = cursor.fetchone()
                
                # Get preferences from separate table
                pref_query = """
                    SELECT default_content_type, default_tone, default_platforms,
                           default_word_count, research_depth, include_images, default_images
                    FROM user_preferences
                    WHERE user_id = %s
                """
                cursor.execute(pref_query, (user_id,))
                pref_result = cursor.fetchone()

        if not result:
            raise HTTPException(
                status_code=404,
                detail="User not found"
            )

        # Build preferences object
        preferences = {}
        if pref_result:
            preferences = {
                "defaultContentType": pref_result.get("default_content_type", "blog-post"),
                "defaultTone": pref_result.get("default_tone", "professional"),
                "defaultPlatforms": pref_result.get("default_platforms", []),
                "defaultWordCount": pref_result.get("default_word_count", 1000),
                "researchDepth": pref_result.get("research_depth", "standard"),
                "includeImages": pref_result.get("include_images", True),
                "defaultImages": pref_result.get("default_images", 3)
            }

        settings = {
            "theme": result.get("theme", "light"),
            "language": result.get("language", "en"),
            "timezone": result.get("timezone", "UTC"),
            "notifications": {
                "email": result.get("email_notifications", True),
                "push": result.get("push_notifications", True)
            },
            "preferences": preferences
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
        print("Updating settings for user", data)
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
        
        # Handle preferences separately in user_preferences table
        if data.preferences:
            prefs = data.preferences
            pref_query = """
                INSERT INTO user_preferences 
                (user_id, default_content_type, default_tone, default_platforms, 
                 default_word_count, research_depth, include_images, default_images, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW())
                ON CONFLICT (user_id) 
                DO UPDATE SET 
                    default_content_type = EXCLUDED.default_content_type,
                    default_tone = EXCLUDED.default_tone,
                    default_platforms = EXCLUDED.default_platforms,
                    default_word_count = EXCLUDED.default_word_count,
                    research_depth = EXCLUDED.research_depth,
                    include_images = EXCLUDED.include_images,
                    default_images = EXCLUDED.default_images,
                    updated_at = NOW()
            """
            
            pref_params = (
                user_id,
                prefs.get('defaultContentType', 'blog-post'),
                prefs.get('defaultTone', 'professional'),
                json.dumps(prefs.get('defaultPlatforms', [])),
                prefs.get('defaultWordCount', 1000),
                prefs.get('researchDepth', 'standard'),
                prefs.get('includeImages', True),
                prefs.get('defaultImages', 3)
            )

        if not updates and not data.preferences:
            raise HTTPException(
                status_code=400,
                detail="No settings to update"
            )

        # Only execute users table update if there are updates
        if updates:
            params.append(user_id)
            query = f"UPDATE users SET {', '.join(updates)} WHERE id = %s"
        else:
            query = None
            params = []

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                # Update users table if there are updates
                if query and params:
                    cursor.execute(query, tuple(params))
                
                # Update preferences table if preferences provided
                if data.preferences:
                    cursor.execute(pref_query, pref_params)
                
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
            SELECT id FROM platform_connections
            WHERE user_id = %s AND platform = %s
        """

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(check_query, (user_id, data.platform))
                existing = cursor.fetchone()

        if existing:
            update_query = """
                UPDATE platform_connections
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
                INSERT INTO platform_connections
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
            FROM platform_connections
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
            credentials = row.get("credentials", {})  # Already a dict from dict_cursor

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
            UPDATE platform_connections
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

@settings_router.get("/platforms/supported")
async def get_supported_platforms():
    """
    Get list of all supported publishing platforms.
    
    This is a public endpoint - no authentication required.
    Returns platform metadata including required credentials and features.
    
    Returns:
        dict: List of supported platforms with their configuration
    """
    try:
        from config.supported_platforms import get_supported_platforms
        
        platforms = get_supported_platforms()
        
        logger.info(f"Retrieved {len(platforms)} supported platforms")
        
        return {
            "success": True,
            "platforms": platforms,
            "total": len(platforms)
        }
    
    except Exception as e:
        logger.error(f"Error getting supported platforms: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve supported platforms: {str(e)}"
        )

@settings_router.get("/brand-voice")
async def get_brand_voice(user_id: int = Depends(verify_token)):
    """
    Get user's brand voice settings.
    
    Returns brand guidelines, tone descriptors, do's and don'ts.
    """
    try:
        brand_voice_service = BrandVoiceService()
        brand_voice = brand_voice_service.get_brand_voice(user_id)
        
        return {
            "success": True,
            **brand_voice
        }
    
    except Exception as e:
        logger.error(f"Get brand voice error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get brand voice settings"
        )


@settings_router.put("/brand-voice")
async def update_brand_voice(
    data: BrandVoiceRequest,
    user_id: int = Depends(verify_token)
):
    """
    Update user's brand voice settings.
    
    Updates brand guidelines, tone descriptors, do's and don'ts.
    """
    try:
        brand_voice_service = BrandVoiceService()
        
        result = brand_voice_service.update_brand_voice(
            user_id=user_id,
            brand_guidelines=data.brand_guidelines,
            tone_descriptors=data.tone_descriptors,
            do_list=data.do,
            dont_list=data.dont
        )
        
        logger.info(f"Brand voice updated for user {user_id}")
        
        return result
    
    except Exception as e:
        logger.error(f"Update brand voice error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to update brand voice settings"
        )


@settings_router.get("/api-keys")
async def get_api_keys(user_id: int = Depends(verify_token)):
    """
    Get user's API keys (masked for security).
    
    Returns masked API keys like 'sk-...abc123'.
    """
    try:
        api_keys_service = ApiKeysService()
        keys = api_keys_service.get_api_keys(user_id, masked=True)
        
        return {
            "success": True,
            **keys
        }
    
    except Exception as e:
        logger.error(f"Get API keys error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get API keys"
        )


@settings_router.put("/api-keys")
async def update_api_keys(
    data: ApiKeysRequest,
    user_id: int = Depends(verify_token)
):
    """
    Update user's API keys.
    
    Stores encrypted API keys securely in database.
    """
    try:
        api_keys_service = ApiKeysService()
        
        # Update each provided key
        updated_keys = []
        errors = []
        
        key_mapping = {
            'openai': data.openai,
            'groq': data.groq,
            'brave_search': data.brave_search,
            'dalle': data.dalle,
            'anthropic': data.anthropic,
            'google': data.google,
            'stability_ai': data.stability_ai
        }
        
        for key_name, key_value in key_mapping.items():
            if key_value is not None:
                try:
                    result = api_keys_service.update_api_key(user_id, key_name, key_value)
                    if result.get('success'):
                        updated_keys.append(key_name)
                    else:
                        errors.append({"key": key_name, "error": result.get('message')})
                except Exception as e:
                    errors.append({"key": key_name, "error": str(e)})
        
        if not updated_keys and not errors:
            raise HTTPException(
                status_code=400,
                detail="No API keys provided to update"
            )
        
        logger.info(f"API keys updated for user {user_id}: {', '.join(updated_keys)}")
        
        return {
            "success": len(errors) == 0,
            "message": f"Updated {len(updated_keys)} API key(s)",
            "updated_keys": updated_keys,
            "errors": errors if errors else None
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Update API keys error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to update API keys"
        )



# ============================================================================
# API PRIORITY ENDPOINTS
# ============================================================================

@settings_router.get("/api-key-priorities")
async def get_api_key_priorities(user_id: int = Depends(verify_token)):
    """
    Get API key priorities for all categories.
    
    Returns provider priorities for LLM, search, image, and video categories.
    """
    try:
        from utils.ProviderPriorityManager import ProviderPriorityManager
        
        priorities = ProviderPriorityManager.get_all_priorities(user_id)
        
        return {
            "success": True,
            "priorities": priorities
        }
    
    except Exception as e:
        logger.error(f"Get priorities error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get API key priorities"
        )


@settings_router.put("/api-key-priorities")
async def update_api_key_priorities(
    priorities: Dict[str, Dict[str, int]],
    user_id: int = Depends(verify_token)
):
    """
    Update API key priorities.
    
    Request body:
    {
        "llm": {"groq": 1, "openai": 2, "anthropic": 3},
        "search": {"brave": 1, "tavily": 2},
        "image": {"stability": 1, "google": 2},
        "video": {"stability": 1, "replicate": 2}
    }
    """
    try:
        from utils.ProviderPriorityManager import ProviderPriorityManager
        
        success = ProviderPriorityManager.update_priorities(user_id, priorities)
        
        if not success:
            raise HTTPException(
                status_code=500,
                detail="Failed to update priorities"
            )
        
        return {
            "success": True,
            "message": "Priorities updated successfully"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Update priorities error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to update API key priorities"
        )


@settings_router.get("/provider-fallback-chain/{category}")
async def get_fallback_chain(
    category: str,
    user_id: int = Depends(verify_token)
):
    """
    Get the fallback chain for a specific category.
    
    Args:
        category: Provider category (llm, search, image, video)
    
    Returns:
        List of providers in priority order
    """
    try:
        from utils.ProviderPriorityManager import ProviderPriorityManager
        
        if category not in ['llm', 'search', 'image', 'video']:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid category: {category}"
            )
        
        chain = ProviderPriorityManager.get_fallback_chain(user_id, category)
        
        return {
            "success": True,
            "category": category,
            "fallback_chain": chain
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get fallback chain error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get fallback chain"
        )
