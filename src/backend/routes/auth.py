"""
Authentication and user management endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from src.backend.db import create_or_update_user, get_user_api_keys

from .dependencies import (
    FRONTEND_URL,
    GOOGLE_CLIENT_ID,
    create_access_token,
    get_current_user_required,
    oauth,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/login")
async def login(request: Request):
    """Initiate Google OAuth login."""
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=500, detail="Google OAuth not configured")

    redirect_uri = request.url_for("auth_callback")
    return await oauth.google.authorize_redirect(request, redirect_uri)


@router.get("/callback")
async def auth_callback(request: Request):
    """Handle Google OAuth callback."""
    try:
        token = await oauth.google.authorize_access_token(request)
        user_info = token.get("userinfo")

        if not user_info:
            raise HTTPException(status_code=400, detail="Failed to get user info")

        # Create or update user in database
        user = create_or_update_user(
            user_id=user_info["sub"],
            email=user_info["email"],
            name=user_info.get("name"),
            picture=user_info.get("picture"),
        )

        # Create JWT token
        access_token = create_access_token({"sub": user["id"], "email": user["email"]})

        # Redirect WITHOUT the token in the URL
        response = RedirectResponse(url=f"{FRONTEND_URL}/scriptorium")

        # Set the token securely in an HttpOnly cookie
        is_secure = FRONTEND_URL.startswith("https")
        response.set_cookie(
            key="access_token",
            value=access_token,
            httponly=True,  # Prevents JavaScript access (XSS protection)
            secure=is_secure,  # Requires HTTPS in production, False for local http
            samesite="none",  # Required for cross-origin (Vercel FE → Railway BE)
            max_age=60 * 60 * 24 * 7,  # 7 days, to match JWT expiration
        )
        return response

    except Exception as e:
        return RedirectResponse(f"{FRONTEND_URL}?error={str(e)}")


@router.get("/logout")
async def logout():
    """Logout by clearing the HttpOnly cookie."""
    # Redirect the user back to the public homepage or login screen
    response = RedirectResponse(url=FRONTEND_URL)

    # Instruct the browser to delete the cookie
    is_secure = FRONTEND_URL.startswith("https")
    response.delete_cookie(key="access_token", httponly=True, secure=is_secure, samesite="none")
    return response


@router.get("/me")
async def get_me(user: dict = Depends(get_current_user_required)):
    """Get current user info."""
    api_keys = get_user_api_keys(user["id"])
    return {
        "id": user["id"],
        "email": user["email"],
        "name": user.get("name"),
        "picture": user.get("picture"),
        "api_keys": api_keys,
    }
