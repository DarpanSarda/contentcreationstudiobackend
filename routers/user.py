from fastapi import APIRouter, Depends, HTTPException, status, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional
from pydantic import BaseModel
from services.UserService import UserService
from services.UserProfileService import UserProfileService
from utils.AuthUtils import AuthUtils
from utils.RedisManager import RedisManager
import logging

user_management_router = APIRouter()
user_service = UserService()
profile_service = UserProfileService()
redis_manager = RedisManager()
logger = logging.getLogger(__name__)
security = HTTPBearer()


class ProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    phone_number: Optional[str] = None
    address_line1: Optional[str] = None
    address_line2: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    postal_code: Optional[str] = None
    profile_picture_url: Optional[str] = None
    bio: Optional[str] = None
    date_of_birth: Optional[str] = None


class ChangePassword(BaseModel):
    old_password: str
    new_password: str


def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Verify JWT token and return user_id"""
    token = credentials.credentials
    print(f"Token received: {token[:20]}...")  # Print first 20 chars for debugging

    # Check blacklist
    if redis_manager.exists(f"blacklist:{token}"):
        raise HTTPException(status_code=401, detail="Token invalid")

    # Verify token
    payload = AuthUtils.verify_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid token")

    return payload.get("user_id")


@user_management_router.get("/profile")
async def get_user_profile(user_id: int = Depends(verify_token)):
    """Get user profile with user information"""
    try:
        # Get profile data
        profile = profile_service.get_profile_by_user_id(user_id)
        if not profile:
            raise HTTPException(status_code=404, detail="Profile not found")

        # Get user data (email, username)
        user = user_service.get_user_by_id(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Combine profile and user data
        return {
            "profile": profile,
            "user": {
                "email": user.get("email"),
                "username": user.get("username"),
                "created_at": user.get("created_at")
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get profile error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get profile")


@user_management_router.put("/profile")
async def update_user_profile(
    data: ProfileUpdate,
    user_id: int = Depends(verify_token)
):
    """Update user profile"""
    try:
        # Convert to dict and remove None values
        profile_data = {k: v for k, v in data.model_dump().items() if v is not None}

        if not profile_data:
            raise HTTPException(status_code=400, detail="No data provided")

        result = profile_service.update_profile(user_id, profile_data)

        if not result["success"]:
            if result["error"] == "PROFILE_NOT_FOUND":
                raise HTTPException(status_code=404, detail="Profile not found")
            raise HTTPException(status_code=400, detail="Update failed")

        return {"message": "Profile updated", "profile": result["profile"]}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Update profile error: {e}")
        raise HTTPException(status_code=500, detail="Failed to update profile")


@user_management_router.post("/change-password")
async def change_password(
    data: ChangePassword,
    authorization: Optional[str] = Header(None)
):
    """Change password - verifies old password first"""
    try:
        # Verify token
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="No token provided")

        token = authorization.replace("Bearer ", "")
        payload = AuthUtils.verify_token(token)
        if not payload:
            raise HTTPException(status_code=401, detail="Invalid token")

        email = payload.get("sub")

        # Get user
        user = user_service.get_user_by_email(email)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Verify old password
        if not AuthUtils.verify_password(data.old_password, user["password"]):
            raise HTTPException(status_code=401, detail="Old password is incorrect")

        # Hash new password
        hashed_password = AuthUtils.hash_password(data.new_password)

        # Update password
        result = user_service.update_user_by_email(email, {"password": hashed_password})

        if not result.get("success"):
            raise HTTPException(status_code=400, detail="Password change failed")

        logger.info(f"Password changed for user: {email}")
        return {"message": "Password changed successfully"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Change password error: {e}")
        raise HTTPException(status_code=500, detail="Password change failed")
