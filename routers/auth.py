from fastapi import APIRouter, Depends, HTTPException, status, Header
from typing import Optional
from services.UserService import UserService
from services.UserProfileService import UserProfileService
from schemas.authSchema import AuthRequest
from utils.AuthUtils import AuthUtils
from utils.RedisManager import RedisManager
import logging

auth_router = APIRouter()
user_service = UserService()
profile_service = UserProfileService()
redis_manager = RedisManager()
logger = logging.getLogger(__name__)

@auth_router.post("/login")
async def login(request: AuthRequest):
    """
    Secure login endpoint with password hashing and JWT tokens.

    Security features:
    - Constant-time password comparison
    - Generic error messages to prevent user enumeration
    - JWT access and refresh tokens
    - Proper error logging
    """
    try:
        email = request.email
        password = request.password

        # Get user from database
        user = user_service.get_user_by_email(email)

        # Generic error message to prevent user enumeration
        # Don't reveal whether email exists or password is wrong
        if not user or isinstance(user, dict) and user.get("error"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password"
            )

        # Verify password using bcrypt
        if not AuthUtils.verify_password(password, user["password"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password"
            )

        # Create JWT tokens
        token_data = {
            "sub": user["email"],
            "user_id": user.get("id"),
            "username": user.get("username")
        }

        access_token = AuthUtils.create_access_token(token_data)
        refresh_token = AuthUtils.create_refresh_token(token_data)

        logger.info(f"Successful login for user: {email}")

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "user": {
                "id": user.get("id"),
                "email": user["email"],
                "username": user.get("username")
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred during login"
        )

@auth_router.post("/register")
async def register(request: AuthRequest):
    """
    Secure registration endpoint with password hashing and JWT tokens.

    Security features:
    - Password hashing with bcrypt
    - JWT access and refresh tokens
    - Proper error logging
    - Duplicate user validation
    """
    try:
        email = request.email
        password = request.password
        username = request.username

        # Check if user already exists
        existing_user = user_service.get_user_by_email(email)
        if existing_user and not isinstance(existing_user, dict) or (isinstance(existing_user, dict) and not existing_user.get("error")):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User already exists"
            )

        # Hash password using bcrypt
        hashed_password = AuthUtils.hash_password(password)

        # Create user in database
        result = user_service.create_new_user(email, hashed_password, username)

        # Check if user creation was successful
        if not result.get("success"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=result.get("message", "Failed to create user")
            )

        # Get the newly created user to get their ID
        new_user = user_service.get_user_by_email(email)

        if not new_user:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to retrieve created user"
            )

        user_id = new_user.get("id")

        # Create user profile with username as full_name
        try:
            profile_data = {
                "full_name": username
            }
            profile_result = profile_service.create_profile(user_id, profile_data)
            if not profile_result.get("success"):
                logger.warning(f"Failed to create profile for user {user_id}: {profile_result.get('error')}")
        except Exception as e:
            logger.error(f"Error creating profile for user {user_id}: {e}")

        # Create JWT tokens
        token_data = {
            "sub": email,
            "user_id": user_id,
            "username": username
        }

        access_token = AuthUtils.create_access_token(token_data)
        refresh_token = AuthUtils.create_refresh_token(token_data)

        logger.info(f"Successful registration for user: {email}")

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "user": {
                "id": user_id,
                "email": email,
                "username": username
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Registration error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred during registration"
        )

@auth_router.post("/logout")
async def logout(authorization: Optional[str] = Header(None)):
    """Logout endpoint - blacklists the token"""
    try:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="No token provided")

        token = authorization.replace("Bearer ", "")

        # Blacklist token for 24 hours (longer than any token expires)
        redis_manager.set(f"blacklist:{token}", "1", expire=86400)

        return {"message": "Logout successful"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Logout error: {e}")
        raise HTTPException(status_code=500, detail="Logout failed")

@auth_router.post("/refresh-token")
async def refresh_token(authorization: Optional[str] = Header(None)):
    """Refresh access token using refresh token"""
    try:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="No token provided")

        token = authorization.replace("Bearer ", "")

        # Check if blacklisted
        if redis_manager.exists(f"blacklist:{token}"):
            raise HTTPException(status_code=401, detail="Token invalid")

        # Verify refresh token
        payload = AuthUtils.verify_token(token, token_type="refresh")
        if not payload:
            raise HTTPException(status_code=401, detail="Invalid refresh token")

        # Create new access token
        token_data = {
            "sub": payload["sub"],
            "user_id": payload.get("user_id"),
            "username": payload.get("username")
        }
        new_access_token = AuthUtils.create_access_token(token_data)

        return {
            "access_token": new_access_token,
            "token_type": "bearer"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Refresh token error: {e}")
        raise HTTPException(status_code=500, detail="Token refresh failed")


@auth_router.post("/reset-password")
async def reset_password(email: str, new_password: str):
    """Reset user password"""
    try:
        # Check if user exists
        user = user_service.get_user_by_email(email)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Hash new password
        hashed_password = AuthUtils.hash_password(new_password)

        # Update password
        result = user_service.update_user_by_email(email, {"password": hashed_password})

        if not result.get("success"):
            raise HTTPException(status_code=400, detail="Password reset failed")

        logger.info(f"Password reset for user: {email}")
        return {"message": "Password reset successful"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Reset password error: {e}")
        raise HTTPException(status_code=500, detail="Password reset failed")
