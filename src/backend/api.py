from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional, List
from pathlib import Path
from pipeline import Pipeline
from models import get_available_models
from db import (
    get_api_key, save_translation, get_user_translations, 
    get_translation, delete_translation, get_user_translation_count,
    UPLOADS_DIR
)
from auth import verify_token

router = APIRouter()
security = HTTPBearer(auto_error=False)

class PipelineResponse(BaseModel):
    ocr_text: str
    corrected_text: str
    rag_context: list[str]
    llm_response: str
    translation_id: Optional[int] = None  # ID of saved translation

class ModelsResponse(BaseModel):
    ocr: list[dict]
    correction: list[dict]
    llm: list[dict]

class TranslationResponse(BaseModel):
    id: int
    image_name: Optional[str]
    image_path: Optional[str]
    ocr_model: Optional[str]
    correction_model: Optional[str]
    llm_model: Optional[str]
    ocr_text: Optional[str]
    corrected_text: Optional[str]
    rag_context: List[str]
    llm_response: Optional[str]
    prompt: Optional[str]
    created_at: str

class TranslationsListResponse(BaseModel):
    translations: List[TranslationResponse]
    total: int
    limit: int
    offset: int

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

@router.get("/models", response_model=ModelsResponse)
async def get_models():
    """Get all available models for each pipeline stage."""
    models = get_available_models()
    return ModelsResponse(
        ocr=models["ocr"],
        correction=models["correction"],
        llm=models["llm"]
    )

@router.post("/pipeline/run", response_model=PipelineResponse)
async def run_pipeline_endpoint(
    prompt: str = Form(""),
    image: UploadFile = File(...),
    ocr_model: str = Form("paddleocr"),
    correction_model: str = Form("skip"),
    llm_model: str = Form("local-llm"),
    ocr_model_variant: Optional[str] = Form(None),
    llm_model_variant: Optional[str] = Form(None),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Run the pipeline with specified models and optional model variants."""
    # Get user's API keys if authenticated
    user_id = get_current_user_id(credentials)
    api_keys = get_user_api_keys_from_db(user_id)
    
    # Get image filename for history
    image_name = image.filename or "uploaded_image"
    
    # Create pipeline with selected models, user's API keys, and model variants
    pipeline = Pipeline.from_model_ids(
        ocr_model=ocr_model,
        correction_model=correction_model,
        llm_model=llm_model,
        api_keys=api_keys,
        ocr_model_variant=ocr_model_variant,
        llm_model_variant=llm_model_variant,
    )
    
    # Read image bytes for processing
    image_bytes = await image.read()
    
    # Run pipeline
    result = await pipeline.run(image_input=image_bytes, prompt=prompt)
    
    # Save translation to history if user is authenticated
    translation_id = None
    if user_id:
        translation_id = save_translation(
            user_id=user_id,
            image_name=image_name,
            image_data=image_bytes,
            ocr_model=ocr_model_variant or ocr_model,
            correction_model=correction_model,
            llm_model=llm_model_variant or llm_model,
            ocr_text=result["ocr_text"],
            corrected_text=result["corrected_text"],
            rag_context=result["rag_context"],
            llm_response=result["llm_response"],
            prompt=prompt
        )
    
    return PipelineResponse(
        ocr_text=result["ocr_text"],
        corrected_text=result["corrected_text"],
        rag_context=result["rag_context"],
        llm_response=result["llm_response"],
        translation_id=translation_id
    )


# Translation History Endpoints

@router.get("/translations", response_model=TranslationsListResponse)
async def list_translations(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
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
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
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
        created_at=str(translation["created_at"])
    )

@router.delete("/translations/{translation_id}")
async def delete_translation_by_id(
    translation_id: int,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Delete a translation from history."""
    user_id = get_current_user_id(credentials)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    deleted = delete_translation(translation_id, user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Translation not found")
    
    return {"status": "deleted", "id": translation_id}

@router.get("/health")
async def health_check():
    return {"status": "ok"}


@router.get("/uploads/{filename}")
async def serve_uploaded_image(filename: str):
    """Serve uploaded images."""
    # Sanitize filename to prevent directory traversal
    safe_filename = Path(filename).name
    filepath = UPLOADS_DIR / safe_filename
    
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="Image not found")
    
    return FileResponse(filepath)
