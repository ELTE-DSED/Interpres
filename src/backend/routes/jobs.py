"""
Batch job processing endpoints.
"""
import uuid
import base64
import asyncio
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException, BackgroundTasks
from db.base import get_db, get_session
from db.models import Job
from .dependencies import security, get_current_user_id, get_user_api_keys_from_db
from sqlalchemy.orm import Session
from services.results import save_pipeline_result

# Modal imports


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/jobs", tags=["jobs"])

# Helper for background processing
async def process_batch_background(
    job_id: str,
    user_id: str,
    files: List[Dict[str, Any]],
    prompt: str,
    pipeline_config: Dict[str, Any]
):
    """
    Orchestrate batch processing using Modal.
    Runs locally in background task, dispatching jobs to Modal.
    """
    logger.info(f"Starting batch job {job_id} for user {user_id} with {len(files)} files.")
    
    # Update job status to 'processing'
    with get_session() as session:
        job = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
        if job:
            job.status = "processing"
            session.commit()
            
    results = []
    completed_results = []
    processing_files = set()
    is_cancelled = False
    
    # Extract config
    ocr_model = pipeline_config.get("ocr_model", "paddleocr")
    correction_model = pipeline_config.get("correction_model", "skip")
    rag_model = pipeline_config.get("rag_model", "chromadb")
    llm_model = pipeline_config.get("llm_model", "local-llm")
    ocr_variant = pipeline_config.get("ocr_model_variant")
    llm_variant = pipeline_config.get("llm_model_variant")
    llm_model_variant = pipeline_config.get("llm_model_variant")
    
    # Helper to check cancellation
    def check_if_cancelled() -> bool:
        with get_session() as session:
            job = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
            return job.status in ("cancelling", "cancelled") if job else True

    # Helper to update progress
    def update_job_progress(completed: list, processing: set, total: int):
        with get_session() as session:
            job = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
            if job:
                job.result_json = {
                    "items": completed,
                    "progress": {
                        "current": len(completed),
                        "total": total,
                        "processing_files": list(processing)
                    }
                }
                job.updated_at = datetime.utcnow()
                session.commit()

    try:
        CONCURRENCY_LIMIT = 5
        semaphore = asyncio.Semaphore(CONCURRENCY_LIMIT)
        
        async def process_single(idx: int, file_info: dict):
            nonlocal is_cancelled
            
            if check_if_cancelled():
                is_cancelled = True
                return None

            filename = file_info.get("filename", f"image_{idx}.png")
            content_b64 = file_info.get("content_b64")
            
            async with semaphore:
                processing_files.add(filename)
                update_job_progress(completed_results, processing_files, len(files))
                
                try:
                    image_bytes = base64.b64decode(content_b64)
                    
                    # Pipeline always runs locally - individual services (OCR, RAG) call Modal internally
                    logger.info(f"Processing {filename} with local pipeline...")
                    from pipeline import Pipeline
                    
                    pipe = Pipeline.from_model_ids(
                        ocr_model=ocr_model,
                        correction_model=correction_model,
                        rag_model=rag_model,
                        llm_model=llm_model,
                        api_keys=pipeline_config.get("api_keys", {}),
                        ocr_model_variant=ocr_variant,
                        llm_model_variant=llm_variant
                    )
                    
                    from services.rag_services import get_user_collection_names
                    user_cols = get_user_collection_names(user_id)
                    
                    pipeline_result = await pipe.run(
                        image_input=image_bytes, 
                        prompt=prompt, 
                        collection_names=user_cols
                    )
                    
                    # Save result locally (common for both paths)
                    translation_id = save_pipeline_result(
                        user_id=user_id,
                        image_name=filename,
                        image_data=image_bytes,
                        pipeline_result=pipeline_result,
                        prompt=prompt,
                        ocr_model=ocr_variant or ocr_model,
                        correction_model=correction_model,
                        llm_model=llm_variant or llm_model
                    )
                    
                    result_item = {
                        "filename": filename,
                        "translation_id": translation_id,
                        "status": "completed"
                    }
                    completed_results.append(result_item)
                    
                except Exception as e:
                    logger.error(f"Error processing {filename}: {e}")
                    completed_results.append({
                        "filename": filename,
                        "status": "failed",
                        "error": str(e)
                    })
                finally:
                    processing_files.discard(filename)
                    update_job_progress(completed_results, processing_files, len(files))

        # Run all tasks
        tasks = [process_single(i, f) for i, f in enumerate(files)]
        await asyncio.gather(*tasks)
        
        # Final update
        final_status = "completed"
        with get_session() as session:
            job = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
            if job:
                if job.status == "cancelled" or is_cancelled:
                    job.status = "cancelled"
                    final_status = "cancelled"
                else:
                    job.status = "completed"
                
                # Only keep successful items in result list for simplicity, or all?
                # keeping all
                job.result_json = {"items": completed_results, "progress": {"current": len(completed_results), "total": len(files), "processing_files": []}}
                job.updated_at = datetime.utcnow()
                session.commit()

    except Exception as e:
        logger.error(f"Job {job_id} failed: {e}")
        with get_session() as session:
            job = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
            if job:
                job.status = "failed"
                job.result_json = {"error": str(e)}
                session.commit()


@router.post("/batch")
async def create_batch_job(
    files: List[UploadFile] = File(...),
    prompt: str = Form(""),
    ocr_model: str = Form("paddleocr"),
    correction_model: str = Form("skip"),
    rag_model: str = Form("chromadb"),
    llm_model: str = Form("local-llm"),
    ocr_model_variant: Optional[str] = Form(None),
    llm_model_variant: Optional[str] = Form(None),
    background_tasks: BackgroundTasks = None, # Inject background tasks
    credentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    Create a batch processing job.
    Accepts multiple files and starts a background task (orchestrated locally, executed on Modal) to process them.
    Reference: Task 5.1 in PLAN-scaling-queue-arch.md
    """
    user_id = get_current_user_id(credentials)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required for batch jobs")
    
    # Get user's API keys
    api_keys = get_user_api_keys_from_db(user_id)
    
    # Read all files to memory
    file_data = []
    for file in files:
        content = await file.read()
        file_data.append({
            "filename": file.filename,
            "content_b64": base64.b64encode(content).decode("utf-8")
        })
    
    # Create Job record
    job_id = uuid.uuid4()
    new_job = Job(
        id=job_id,
        user_id=user_id,
        status="queued",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
        result_json={}
    )
    db.add(new_job)
    db.commit()
    
    # Prepare pipeline config
    pipeline_config = {
        "ocr_model": ocr_model,
        "correction_model": correction_model,
        "rag_model": rag_model,
        "llm_model": llm_model,
        "api_keys": api_keys,
        "ocr_model_variant": ocr_model_variant,
        "llm_model_variant": llm_model_variant
    }
    
    # Start Background Task
    if background_tasks:
        background_tasks.add_task(
            process_batch_background,
            job_id=str(job_id),
            user_id=user_id,
            files=file_data,
            prompt=prompt,
            pipeline_config=pipeline_config
        )
    
    return {"job_id": str(job_id), "status": "queued", "message": "Job started on Modal remote worker."}


@router.get("/{job_id}")
async def get_job_status(
    job_id: str,
    credentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    Get the status of a specific job.
    Reference: Task 5.2 in PLAN-scaling-queue-arch.md
    """
    user_id = get_current_user_id(credentials)
    
    try:
        job_uuid = uuid.UUID(job_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID format")
    
    job = db.query(Job).filter(Job.id == job_uuid).first()
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
        
    # Optional: Verify user owns the job
    if job.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to view this job")
    
    return {
        "job_id": str(job.id),
        "status": job.status,
        "created_at": job.created_at,
        "updated_at": job.updated_at,
        "result": job.result_json
    }


@router.delete("/{job_id}")
async def cancel_job(
    job_id: str,
    credentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    Cancel a running batch job.
    Updates DB status, which is checked by the background task loop.
    """
    user_id = get_current_user_id(credentials)
    
    try:
        job_uuid = uuid.UUID(job_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID format")
    
    job = db.query(Job).filter(Job.id == job_uuid).first()
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
        
    if job.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to cancel this job")
    
    if job.status in ["completed", "failed", "cancelled"]:
        raise HTTPException(status_code=400, detail=f"Job already {job.status}")
    
    # Set status to 'cancelled'. The background task checks this.
    job.status = "cancelled"
    job.updated_at = datetime.utcnow()
    db.commit()
    
    return {"job_id": str(job.id), "status": "cancelled", "message": "Job cancellation requested."}
