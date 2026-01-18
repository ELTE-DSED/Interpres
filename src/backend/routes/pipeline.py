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


@router.post("/pipeline/run", response_model=PipelineResponse)
async def run_pipeline_endpoint(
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
        rag_model=rag_model,
        llm_model=llm_model,
        api_keys=api_keys,
        ocr_model_variant=ocr_model_variant,
        llm_model_variant=llm_model_variant,
    )
    
    # Read image bytes for processing
    image_bytes = await image.read()
    
    # Determine RAG collections
    collection_names = None
    if user_id and rag_model == "chromadb":
        from services.rag_services import get_user_collection_names
        collection_names = get_user_collection_names(user_id)
    
    # Run pipeline
    result = await pipeline.run(image_input=image_bytes, prompt=prompt, collection_names=collection_names)
    
    # Save translation to history if user is authenticated
    translation_id = None
    if user_id:
        translation_id = save_translation(
            user_id=user_id,
            image_name=image_name,
            image_data=image_bytes,
            ocr_model=ocr_model_variant or ocr_model,
            correction_model=correction_model,
            rag_model=rag_model,
            llm_model=llm_model_variant or llm_model,
            ocr_text=result["ocr_text"],
            corrected_text=result["corrected_text"],
            rag_context=result["rag_context"],
            llm_response=result["llm_response"],
            prompt=prompt,
            final_prompt=result.get("final_prompt")
        )
    
    return PipelineResponse(
        ocr_text=result["ocr_text"],
        corrected_text=result["corrected_text"],
        rag_context=result["rag_context"],
        llm_response=result["llm_response"],
        final_prompt=result["final_prompt"],
        translation_id=translation_id
    )


@router.post("/pipeline/run/stream")
async def run_pipeline_stream(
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
    """Run the pipeline with streaming status updates via SSE."""
    import asyncio
    
    # Get user's API keys if authenticated
    user_id = get_current_user_id(credentials)
    api_keys = get_user_api_keys_from_db(user_id)
    
    # Get image filename for history
    image_name = image.filename or "uploaded_image"
    
    # Create pipeline with selected models
    pipeline = Pipeline.from_model_ids(
        ocr_model=ocr_model,
        correction_model=correction_model,
        rag_model=rag_model,
        llm_model=llm_model,
        api_keys=api_keys,
        ocr_model_variant=ocr_model_variant,
        llm_model_variant=llm_model_variant,
    )
    
    # Read image bytes for processing
    image_bytes = await image.read()
    
    async def event_generator():
        # Determine RAG collections
        collection_names = None
        if user_id and rag_model == "chromadb":
            from services.rag_services import get_user_collection_names
            collection_names = get_user_collection_names(user_id)
            
        final_result = None
        async for event in pipeline.run_streaming(image_input=image_bytes, prompt=prompt, collection_names=collection_names):
            if event.get("stage") == "done":
                final_result = event.get("result")
            # Send SSE event
            yield f"data: {json.dumps(event)}\n\n"
            # Force flush
            await asyncio.sleep(0)
        
        # Save translation to history if user is authenticated
        translation_id = None
        if user_id and final_result:
            from services.results import save_pipeline_result
            pipeline_result = final_result
            
            translation_id = save_pipeline_result(
                user_id=user_id,
                image_name=image_name,
                image_data=image_bytes,
                pipeline_result=pipeline_result,
                prompt=prompt,
                ocr_model=ocr_model_variant or ocr_model,
                correction_model=correction_model,
                rag_model=rag_model,
                llm_model=llm_model_variant or llm_model
            )
            # Send translation_id event
            yield f"data: {json.dumps({'stage': 'saved', 'translation_id': translation_id})}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
            "Content-Type": "text/event-stream",
        }
    )
