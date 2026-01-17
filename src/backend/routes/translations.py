"""
Translation history management endpoints.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional
from db import (
    get_user_translations, get_translation, delete_translation,
    delete_all_translations, get_user_translation_count
)
from .schemas import TranslationResponse, TranslationsListResponse
from .dependencies import security, get_current_user_id

router = APIRouter()


@router.get("/translations", response_model=TranslationsListResponse)
async def list_translations(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    credentials = Depends(security),
):
    """Get user's translation history."""
    user_id = get_current_user_id(credentials)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    translations = get_user_translations(user_id, limit=limit, offset=offset)
    total = get_user_translation_count(user_id)
    
    return TranslationsListResponse(
        translations=[
            TranslationResponse(
                id=t["id"],
                image_name=t["image_name"],
                image_path=t.get("image_path"),
                ocr_model=t["ocr_model"],
                correction_model=t["correction_model"],
                llm_model=t["llm_model"],
                ocr_text=t["ocr_text"],
                corrected_text=t["corrected_text"],
                rag_context=t["rag_context"],
                llm_response=t["llm_response"],
                prompt=t["prompt"],
                final_prompt=t.get("final_prompt"),
                created_at=str(t["created_at"])
            )
            for t in translations
        ],
        total=total,
        limit=limit,
        offset=offset
    )


@router.get("/translations/{translation_id}", response_model=TranslationResponse)
async def get_translation_by_id(
    translation_id: int,
    credentials = Depends(security),
):
    """Get a specific translation by ID."""
    user_id = get_current_user_id(credentials)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    translation = get_translation(translation_id, user_id)
    if not translation:
        raise HTTPException(status_code=404, detail="Translation not found")
    
    return TranslationResponse(
        id=translation["id"],
        image_name=translation["image_name"],
        image_path=translation.get("image_path"),
        ocr_model=translation["ocr_model"],
        correction_model=translation["correction_model"],
        llm_model=translation["llm_model"],
        ocr_text=translation["ocr_text"],
        corrected_text=translation["corrected_text"],
        rag_context=translation["rag_context"],
        llm_response=translation["llm_response"],
        prompt=translation["prompt"],
        final_prompt=translation.get("final_prompt"),
        created_at=str(translation["created_at"])
    )


@router.delete("/translations/{translation_id}")
async def delete_translation_by_id(
    translation_id: int,
    credentials = Depends(security),
):
    """Delete a translation from history."""
    user_id = get_current_user_id(credentials)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    deleted = delete_translation(translation_id, user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Translation not found")
    
    return {"status": "deleted", "id": translation_id}


@router.delete("/translations")
async def delete_all_translations_endpoint(
    credentials = Depends(security),
):
    """Delete all translations for the authenticated user."""
    user_id = get_current_user_id(credentials)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    deleted_count = delete_all_translations(user_id)
    return {"status": "deleted", "count": deleted_count}
