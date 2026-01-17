"""
Shared dependencies and utilities for routes.
"""
import os
from datetime import datetime, timedelta
from typing import Optional
from fastapi import Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from authlib.integrations.starlette_client import OAuth
from db import get_api_key, get_user

# Security
security = HTTPBearer(auto_error=False)

# JWT Configuration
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


def get_current_user_id(credentials: Optional[HTTPAuthorizationCredentials]) -> Optional[str]:
    """Extract user ID from credentials if valid."""
    if not credentials:
        return None
    try:
        payload = verify_token(credentials.credentials)
        return payload.get("sub") if payload else None
    except:
        return None


def get_user_api_keys_from_db(user_id: Optional[str]) -> dict:
    """Get all API keys for a user from database."""
    if not user_id:
        return {}
    
    keys = {}
    for provider in ["gemini", "openai"]:
        key = get_api_key(user_id, provider)
        if key:
            keys[provider] = key
    return keys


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
    from fastapi import HTTPException
    user = get_current_user_optional(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user

# Alias for backward compatibility
get_current_user = get_current_user_required

