"""
Pipeline execution endpoints.
"""
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException
from fastapi.responses import StreamingResponse
from typing import Optional
from pipeline import Pipeline
from models import get_available_models
from db import save_translation
from .schemas import PipelineResponse, ModelsResponse
from .dependencies import security, get_current_user_id, get_user_api_keys_from_db
import json
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/models", response_model=ModelsResponse)
async def get_models():
    """Get all available models for each pipeline stage."""
    models = get_available_models()
    return ModelsResponse(
        ocr=models["ocr"],
        correction=models["correction"],
        llm=models["llm"],
        rag=models["rag"]
    )

@router.post("/pipeline/run")
async def run_pipeline(
    prompt: str = Form(""),
    image: UploadFile = File(...),
    ocr_model: str = Form("paddleocr"),
    correction_model: str = Form("skip"),
    rag_model: str = Form("chromadb"),
    llm_model: str = Form("local-llm"),
    ocr_model_variant: Optional[str] = Form(None),
    llm_model_variant: Optional[str] = Form(None),
    credentials = Depends(security),
):
    """Run the pipeline with streaming. Pipeline runs locally with Modal for OCR/embeddings."""
    import asyncio
    
    user_id = get_current_user_id(credentials)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required to run pipeline")
        
    api_keys = get_user_api_keys_from_db(user_id)
    image_name = image.filename or "uploaded_image"
    image_bytes = await image.read()
    
    async def event_generator():
        final_result = None
        
        # Pipeline always runs locally - individual services (OCR, RAG) call Modal internally
        logger.info("Running local streaming pipeline...")
        pipeline = Pipeline.from_model_ids(
            ocr_model=ocr_model,
            correction_model=correction_model,
            rag_model=rag_model,
            llm_model=llm_model,
            api_keys=api_keys,
            ocr_model_variant=ocr_model_variant,
            llm_model_variant=llm_model_variant,
        )
        
        collection_names = None
        if user_id and rag_model == "chromadb":
            from services.rag_services import get_user_collection_names
            collection_names = get_user_collection_names(user_id)
            
        async for event in pipeline.run_streaming(image_input=image_bytes, prompt=prompt, collection_names=collection_names):
            if event.get("stage") == "done":
                final_result = event.get("result")
            yield f"data: {json.dumps(event)}\n\n"
            await asyncio.sleep(0)
        
        # Save translation
        if user_id and final_result:
            from services.results import save_pipeline_result
            
            translation_id = save_pipeline_result(
                user_id=user_id,
                image_name=image_name,
                image_data=image_bytes,
                pipeline_result=final_result,
                prompt=prompt,
                ocr_model=ocr_model_variant or ocr_model,
                correction_model=correction_model,
                rag_model=rag_model,
                llm_model=llm_model_variant or llm_model
            )
            yield f"data: {json.dumps({'stage': 'saved', 'translation_id': translation_id})}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "Content-Type": "text/event-stream",
        }
    )
