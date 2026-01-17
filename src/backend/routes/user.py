"""
User profile and API key management routes.
"""
from fastapi import APIRouter, Request, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional
from db import get_user_api_keys, get_masked_api_keys, save_api_key, delete_api_key
from db.api_keys import get_all_api_keys, set_active_api_key, delete_api_key_by_id
from .dependencies import get_current_user_required

router = APIRouter(prefix="/user", tags=["user"])

class SaveApiKeyRequest(BaseModel):
    api_key: str
    name: Optional[str] = "Default"
    set_active: Optional[bool] = True

class SetActiveKeyRequest(BaseModel):
    key_id: int

# API Key management routes
@router.post("/api-keys/{provider}")
async def save_user_api_key(
    provider: str,
    body: SaveApiKeyRequest,
    user: dict = Depends(get_current_user_required)
):
    """Save an API key for a provider."""
    key_id = save_api_key(
        user["id"],
        provider,
        body.api_key,
        name=body.name or "Default",
        set_active=body.set_active if body.set_active is not None else True
    )
    return {"message": f"API key for {provider} saved successfully", "key_id": key_id}


@router.delete("/api-keys/{provider}")
async def delete_user_api_key(
    provider: str,
    user: dict = Depends(get_current_user_required)
):
    """Delete all API keys for a provider."""
    delete_api_key(user["id"], provider)
    return {"message": f"API keys for {provider} deleted"}


@router.delete("/api-keys/id/{key_id}")
async def delete_api_key_by_id_route(
    key_id: int,
    user: dict = Depends(get_current_user_required)
):
    """Delete a specific API key by ID."""
    success = delete_api_key_by_id(user["id"], key_id)
    if not success:
        raise HTTPException(status_code=404, detail="API key not found")
    return {"message": "API key deleted"}


@router.post("/api-keys/activate")
async def activate_api_key(
    body: SetActiveKeyRequest,
    user: dict = Depends(get_current_user_required)
):
    """Set a specific API key as active for its provider."""
    success = set_active_api_key(user["id"], body.key_id)
    if not success:
        raise HTTPException(status_code=404, detail="API key not found")
    return {"message": "API key activated"}


@router.get("/api-keys")
async def list_user_api_keys(user: dict = Depends(get_current_user_required)):
    """List which providers have active API keys saved."""
    return get_user_api_keys(user["id"])


@router.get("/api-keys/all")
async def list_all_api_keys(user: dict = Depends(get_current_user_required)):
    """List all API keys for a user with masked values."""
    return get_all_api_keys(user["id"])


@router.get("/api-keys/masked")
async def list_masked_api_keys(user: dict = Depends(get_current_user_required)):
    """Get masked active API keys for display (first 4 + last 4 chars visible)."""
    return get_masked_api_keys(user["id"])
