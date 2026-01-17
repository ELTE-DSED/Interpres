"""
User profile and API key management routes.
"""
from fastapi import APIRouter, Request, HTTPException, Depends
from db import get_user_api_keys, get_masked_api_keys, save_api_key, delete_api_key
from .dependencies import get_current_user_required

router = APIRouter(prefix="/user", tags=["user"])

# API Key management routes
@router.post("/api-keys/{provider}")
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


@router.delete("/api-keys/{provider}")
async def delete_user_api_key(
    provider: str,
    user: dict = Depends(get_current_user_required)
):
    """Delete an API key for a provider."""
    delete_api_key(user["id"], provider)
    return {"message": f"API key for {provider} deleted"}


@router.get("/api-keys")
async def list_user_api_keys(user: dict = Depends(get_current_user_required)):
    """List which providers have API keys saved."""
    return get_user_api_keys(user["id"])


@router.get("/api-keys/masked")
async def list_masked_api_keys(user: dict = Depends(get_current_user_required)):
    """Get masked API keys for display (first 4 + last 4 chars visible)."""
    return get_masked_api_keys(user["id"])
