"""
Shared dependencies and utilities for routes.
"""

import os
from datetime import UTC, datetime, timedelta

from authlib.integrations.starlette_client import OAuth
from fastapi import Request
from jose import JWTError, jwt
from src.backend.db import get_user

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


def create_access_token(data: dict, expires_delta: timedelta | None = None):
    """Create a JWT access token."""
    to_encode = data.copy()
    expire = datetime.now(UTC) + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(token: str) -> dict | None:
    """Verify and decode a JWT token."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None


def _extract_token(request: Request) -> str | None:
    """Extract JWT from Authorization: Bearer header."""
    auth_header = request.headers.get("authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:]
    return None


def get_current_user_id(request: Request) -> str | None:
    """Extract user ID from token."""
    token = _extract_token(request)
    if not token:
        return None
    try:
        payload = verify_token(token)
        return payload.get("sub") if payload else None
    except Exception:
        return None


def get_user_api_keys_from_db(user_id: str | None) -> dict:
    """Get all active decrypted API keys for a user in a single DB query."""
    if not user_id:
        return {}

    from src.backend.db.api_keys import get_active_api_keys_batch

    return get_active_api_keys_batch(user_id)


def get_current_user_optional(request: Request) -> dict | None:
    """Get current user from token (optional - returns None if not authenticated)."""
    token = _extract_token(request)
    if not token:
        return None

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


def get_current_user_id_required(request: Request) -> str:
    """Extract user ID from token, raising 401 if not authenticated."""
    from fastapi import HTTPException

    user_id = get_current_user_id(request)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user_id


def build_pipeline_config(
    user_id: str,
    *,
    ocr_model: str,
    correction_model: str,
    rag_model: str,
    llm_model: str,
    ocr_model_variant: str | None,
    correction_model_variant: str | None,
    llm_model_variant: str | None,
    collection_names: str | None,
) -> dict:
    """Build a pipeline config dict from Form params. Shared by pipeline and jobs routes."""
    import json

    from fastapi import HTTPException

    # Validate pipeline combination
    ocr_active = ocr_model != "skip"
    correction_active = correction_model != "skip"
    rag_active = rag_model != "skip"
    llm_active = llm_model != "skip"

    if not llm_active:
        raise HTTPException(status_code=400, detail="LLM is required for all pipeline configurations.")

    if (correction_active or rag_active) and not ocr_active:
        raise HTTPException(
            status_code=400,
            detail="OCR is required when Correction or RAG is enabled.",
        )

    parsed_collection_names = json.loads(collection_names) if collection_names else None

    if rag_active and not parsed_collection_names:
        raise HTTPException(
            status_code=400,
            detail="At least one collection must be selected when RAG is enabled.",
        )

    api_keys = get_user_api_keys_from_db(user_id)

    # Validate required API keys exist before starting the pipeline
    if llm_model in ("gemini", "openai") and not api_keys.get(llm_model):
        raise HTTPException(
            status_code=400,
            detail=f"No {llm_model.upper()} API key found. Please add one in Settings → API Keys.",
        )

    return {
        "ocr_model": ocr_model,
        "correction_model": correction_model,
        "rag_model": rag_model,
        "llm_model": llm_model,
        "api_keys": api_keys,
        "ocr_model_variant": ocr_model_variant,
        "correction_model_variant": correction_model_variant,
        "llm_model_variant": llm_model_variant,
        "collection_names": parsed_collection_names,
    }
