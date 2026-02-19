"""
Translation history management endpoints.
"""

from fastapi import APIRouter, HTTPException, Query, Request

from db import (
    delete_all_translations,
    delete_translation,
    get_translation,
    get_user_translation_count,
    get_user_translations,
    share_translation,
    unshare_translation,
    get_shared_translation,
)

from .dependencies import get_current_user_id
from .schemas import TranslationResponse, TranslationsListResponse

router = APIRouter()


@router.get("/translations", response_model=TranslationsListResponse)
async def list_translations(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    request: Request = None,
):
    """Get user's translation history."""
    user_id = get_current_user_id(request)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    translations = get_user_translations(user_id, limit=limit, offset=offset)
    total = get_user_translation_count(user_id)

    return TranslationsListResponse(
        translations=[TranslationResponse(**t) for t in translations],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/translations/{translation_id}", response_model=TranslationResponse)
async def get_translation_by_id(
    translation_id: int,
    request: Request = None,
):
    """Get a specific translation by ID."""
    user_id = get_current_user_id(request)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    translation = get_translation(translation_id, user_id)
    if not translation:
        raise HTTPException(status_code=404, detail="Translation not found")

    return TranslationResponse(**translation)


@router.delete("/translations/{translation_id}")
async def delete_translation_by_id(
    translation_id: int,
    request: Request = None,
):
    """Delete a translation from history."""
    user_id = get_current_user_id(request)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    deleted = delete_translation(translation_id, user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Translation not found")

    return {"status": "deleted", "id": translation_id}


@router.delete("/translations")
async def delete_all_translations_endpoint(
    request: Request = None,
):
    """Delete all translations for the authenticated user."""
    user_id = get_current_user_id(request)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    deleted_count = delete_all_translations(user_id)
    return {"status": "deleted", "count": deleted_count}


@router.post("/translations/{translation_id}/share")
async def share_translation_endpoint(
    translation_id: int,
    request: Request = None,
):
    """Enable sharing for a translation."""
    user_id = get_current_user_id(request)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    share_id = share_translation(translation_id, user_id)
    if not share_id:
        raise HTTPException(status_code=404, detail="Translation not found")

    return {"status": "shared", "share_id": share_id}


@router.post("/translations/{translation_id}/unshare")
async def unshare_translation_endpoint(
    translation_id: int,
    request: Request = None,
):
    """Disable sharing for a translation."""
    user_id = get_current_user_id(request)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    success = unshare_translation(translation_id, user_id)
    if not success:
        raise HTTPException(status_code=404, detail="Translation not found")

    return {"status": "unshared"}


@router.get("/public/translations/{share_id}", response_model=TranslationResponse)
async def get_public_translation_endpoint(
    share_id: str,
):
    """Get a shared translation by share_id (no auth required)."""
    translation = get_shared_translation(share_id)
    if not translation:
        raise HTTPException(status_code=404, detail="Translation not found or not shared")

    return TranslationResponse(**translation)

