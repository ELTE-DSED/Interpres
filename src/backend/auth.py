"""
Authentication module with Google OAuth2.
"""
import os
from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Request, HTTPException, Depends
from fastapi.responses import RedirectResponse
from authlib.integrations.starlette_client import OAuth
from jose import jwt, JWTError
from starlette.config import Config
from db import create_or_update_user, get_user, save_api_key, get_api_key, get_user_api_keys, get_masked_api_keys, delete_api_key

router = APIRouter(prefix="/auth", tags=["auth"])

# Configuration
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "your-secret-key-change-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days

# Google OAuth setup
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000")

oauth = OAuth()
oauth.register(
    name="google",
    client_id=GOOGLE_CLIENT_ID,
    client_secret=GOOGLE_CLIENT_SECRET,
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"},
)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Create a JWT access token."""
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def verify_token(token: str) -> Optional[dict]:
    """Verify and decode a JWT token."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None

def get_current_user_optional(request: Request) -> Optional[dict]:
    """Get current user from token (optional - returns None if not authenticated)."""
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return None
    
    token = auth_header.split(" ")[1]
    payload = verify_token(token)
    if not payload:
        return None
    
    user = get_user(payload.get("sub"))
    return user

def get_current_user_required(request: Request) -> dict:
    """Get current user from token (required - raises 401 if not authenticated)."""
    user = get_current_user_optional(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user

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
api_keys_router = APIRouter(prefix="/user/api-keys", tags=["api-keys"])

@api_keys_router.post("/{provider}")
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

@api_keys_router.delete("/{provider}")
async def delete_user_api_key(
    provider: str,
    user: dict = Depends(get_current_user_required)
):
    """Delete an API key for a provider."""
    delete_api_key(user["id"], provider)
    return {"message": f"API key for {provider} deleted"}

@api_keys_router.get("/")
async def list_user_api_keys(user: dict = Depends(get_current_user_required)):
    """List which providers have API keys saved."""
    return get_user_api_keys(user["id"])


@api_keys_router.get("/masked")
async def list_masked_api_keys(user: dict = Depends(get_current_user_required)):
    """Get masked API keys for display (first 4 + last 4 chars visible)."""
    return get_masked_api_keys(user["id"])
