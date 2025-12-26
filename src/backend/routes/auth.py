"""
Authentication and user management endpoints.
"""
from fastapi import APIRouter, Request, HTTPException, Depends
from fastapi.responses import RedirectResponse
from db import create_or_update_user, get_user_api_keys, get_masked_api_keys, save_api_key, delete_api_key
from .dependencies import (
    oauth, create_access_token, verify_token, 
    get_current_user_required, FRONTEND_URL, GOOGLE_CLIENT_ID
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
            picture=user_info.get("picture")
        )
        
        # Create JWT token
        access_token = create_access_token({"sub": user["id"], "email": user["email"]})
        
        # Redirect to frontend with token
        return RedirectResponse(f"{FRONTEND_URL}?token={access_token}")
    
    except Exception as e:
        return RedirectResponse(f"{FRONTEND_URL}?error={str(e)}")


@router.get("/logout")
async def logout():
    """Logout (client-side token deletion)."""
    return {"message": "Logout successful. Please delete the token client-side."}


@router.get("/me")
async def get_me(user: dict = Depends(get_current_user_required)):
    """Get current user info."""
    api_keys = get_user_api_keys(user["id"])
    return {
        "id": user["id"],
        "email": user["email"],
        "name": user.get("name"),
        "picture": user.get("picture"),
        "api_keys": api_keys
    }


# API Key management routes
@router.post("/user/api-keys/{provider}")
async def save_user_api_key(
    provider: str,
    request: Request,
    user: dict = Depends(get_current_user_required)
):
    """Save an API key for a provider."""
    body = await request.json()
    api_key = body.get("api_key")
    if not api_key:
        raise HTTPException(status_code=400, detail="api_key is required")
    
    save_api_key(user["id"], provider, api_key)
    return {"message": f"API key for {provider} saved successfully"}


@router.delete("/user/api-keys/{provider}")
async def delete_user_api_key(
    provider: str,
    user: dict = Depends(get_current_user_required)
):
    """Delete an API key for a provider."""
    delete_api_key(user["id"], provider)
    return {"message": f"API key for {provider} deleted"}


@router.get("/user/api-keys")
async def list_user_api_keys(user: dict = Depends(get_current_user_required)):
    """List which providers have API keys saved."""
    return get_user_api_keys(user["id"])


@router.get("/user/api-keys/masked")
async def list_masked_api_keys(user: dict = Depends(get_current_user_required)):
    """Get masked API keys for display (first 4 + last 4 chars visible)."""
    return get_masked_api_keys(user["id"])
