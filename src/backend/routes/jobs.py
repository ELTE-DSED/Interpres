"""
Batch job processing endpoints.
"""
import uuid
import base64
from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException, BackgroundTasks
from db.base import get_db, get_session
from db.models import Job
from .dependencies import security, get_current_user_id, get_user_api_keys_from_db
from tasks import process_batch_task
from sqlalchemy.orm import Session

router = APIRouter(prefix="/jobs", tags=["jobs"])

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
    credentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    Create a batch processing job.
    Accepts multiple files and starts a background task to process them.
    Reference: Task 5.1 in PLAN-scaling-queue-arch.md
    """
    user_id = get_current_user_id(credentials)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required for batch jobs")
    
    # Get user's API keys
    api_keys = get_user_api_keys_from_db(user_id)
    
    # Read all files to memory (concurrency is controlled by semaphore in task)
    # For now, we assume reasonable load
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
    
    # Trigger Celery Task
    task = process_batch_task.delay(
        job_id=str(job_id),
        user_id=user_id,
        files=file_data,
        prompt=prompt,
        pipeline_config=pipeline_config
    )
    
    # Store task_id in job for later cancellation
    new_job.result_json = {"task_id": task.id}
    db.commit()
    
    return {"job_id": str(job_id), "status": "queued", "task_id": task.id}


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
    Cancel a running batch job by revoking the Celery task.
    """
    from celery.app.control import Control
    from tasks import celery_app
    
    user_id = get_current_user_id(credentials)
    
    try:
        job_uuid = uuid.UUID(job_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID format")
    
    job = db.query(Job).filter(Job.id == job_uuid).first()
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
        
    # Verify user owns the job
    if job.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to cancel this job")
    
    # Check if job can be cancelled
    if job.status in ["completed", "failed", "cancelled"]:
        raise HTTPException(status_code=400, detail=f"Job already {job.status}")
    
    # Set status to 'cancelled' immediately for instant UI feedback
    # The background task will detect this and stop processing remaining files
    job.status = "cancelled"
    job.updated_at = datetime.utcnow()
    db.commit()
    
    return {"job_id": str(job.id), "status": "cancelled", "message": "Job cancelled."}
