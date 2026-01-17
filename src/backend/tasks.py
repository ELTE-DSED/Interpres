"""
Celery background tasks for Interpres.
"""
import asyncio
import logging
import base64
import uuid
from typing import List, Dict, Any, Optional
from datetime import datetime
from celery import shared_task
from celery_config import celery_app

# Import DB and Models
from db.base import get_session
from db.models import Job, Translation
from db.translations import save_translation
from pipeline import Pipeline

logger = logging.getLogger(__name__)

async def run_pipeline_async(
    image_data: bytes,
    original_name: str,
    prompt: str,
    ocr_model: str,
    correction_model: str,
    rag_model: str,
    llm_model: str,
    api_keys: Optional[Dict[str, str]],
    ocr_variant: Optional[str] = None,
    llm_variant: Optional[str] = None
) -> Dict[str, Any]:
    """Helper to run the pipeline asynchronously."""
    
    # Initialize pipeline with specified models
    pipeline = Pipeline.from_model_ids(
        ocr_model=ocr_model,
        correction_model=correction_model,
        rag_model=rag_model,
        llm_model=llm_model,
        api_keys=api_keys,
        ocr_model_variant=ocr_variant,
        llm_model_variant=llm_variant
    )
    
    # Run pipeline (non-streaming for background tasks)
    result = await pipeline.run(image_input=image_data, prompt=prompt)
    return result

@celery_app.task(bind=True, name="process_batch_task")
def process_batch_task(
    self,
    job_id: str,
    user_id: str,
    files: List[Dict[str, Any]], # List of {filename: str, content_b64: str}
    prompt: str,
    pipeline_config: Dict[str, Any]
):
    """
    Process a batch of images using the pipeline.
    """
    logger.info(f"Starting batch job {job_id} for user {user_id} with {len(files)} files.")
    
    # Update job status to 'processing'
    with get_session() as session:
        job = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
        if job:
            job.status = "processing"
            session.commit()
    
    results = []
    
    try:
        # Extract config
        ocr_model = pipeline_config.get("ocr_model", "paddleocr")
        correction_model = pipeline_config.get("correction_model", "skip")
        rag_model = pipeline_config.get("rag_model", "chromadb")
        llm_model = pipeline_config.get("llm_model", "local-llm")
        api_keys = pipeline_config.get("api_keys", {})
        ocr_variant = pipeline_config.get("ocr_model_variant")
        llm_variant = pipeline_config.get("llm_model_variant")

        # Process each file
        for idx, file_info in enumerate(files):
            filename = file_info.get("filename", f"image_{idx}.png")
            content_b64 = file_info.get("content_b64")
            
            if not content_b64:
                continue
            
            image_bytes = base64.b64decode(content_b64)
            
            # Run pipeline sync wrapper
            # Since Celery is sync, and pipeline is async, we use asyncio.run
            # Note: For efficiency in production with many workers, using an async worker
            # like gevent or uvloop is better, but asyncio.run is fine for simple tasks per process.
            pipeline_result = asyncio.run(
                run_pipeline_async(
                    image_bytes,
                    filename,
                    prompt,
                    ocr_model,
                    correction_model,
                    rag_model,
                    llm_model,
                    api_keys,
                    ocr_variant,
                    llm_variant
                )
            )
            
            # Save Translation to DB
            translation_id = save_translation(
                user_id=user_id,
                image_name=filename,
                image_data=image_bytes,
                ocr_model=ocr_model,
                correction_model=correction_model,
                llm_model=llm_model,
                ocr_text=pipeline_result["ocr_text"],
                corrected_text=pipeline_result["corrected_text"],
                rag_context=pipeline_result["rag_context"],
                llm_response=pipeline_result["llm_response"],
                prompt=prompt,
                final_prompt=pipeline_result["final_prompt"]
            )
            
            results.append({
                "filename": filename,
                "translation_id": translation_id,
                "status": "completed"
            })
            
            # Update progress (optional, could store in redis)
            self.update_state(state='PROGRESS', meta={'current': idx + 1, 'total': len(files)})

        # Update Job status to 'completed'
        with get_session() as session:
            job = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
            if job:
                job.status = "completed"
                job.result_json = {"items": results}
                job.updated_at = datetime.utcnow()
                session.commit()
                
        logger.info(f"Job {job_id} completed successfully.")
        return {"status": "completed", "results": results}

    except Exception as e:
        logger.error(f"Job {job_id} failed: {e}")
        # Update Job status to 'failed'
        with get_session() as session:
            job = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
            if job:
                job.status = "failed"
                job.result_json = {"error": str(e)}
                job.updated_at = datetime.utcnow()
                session.commit()
        raise e
