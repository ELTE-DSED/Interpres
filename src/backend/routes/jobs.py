"""
Batch job processing endpoints.
"""

import asyncio
import base64
import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session
from src.backend.db.base import get_db, get_session
from src.backend.db.models import Job
from src.backend.services.pipeline import save_pipeline_result
from src.backend.services.rag_services import get_user_collection_names

from .dependencies import build_pipeline_config, get_current_user_id, get_current_user_id_required

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("")
async def list_jobs(request: Request, db: Session = Depends(get_db)):
    """List jobs for the current user."""
    user_id = get_current_user_id_required(request)

    jobs = db.query(Job).filter(Job.user_id == user_id).order_by(Job.created_at.desc()).limit(5).all()

    return [
        {
            "id": str(job.id),
            "status": job.status,
            "created_at": job.created_at,
            "updated_at": job.updated_at,
            "result_json": job.result_json,
        }
        for job in jobs
    ]


# Helper for background processing
async def process_batch_background(
    job_id: str, user_id: str, files: list[dict[str, Any]], prompt: str, pipeline_config: dict[str, Any]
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

    completed_results = []
    processing_files = set()
    is_cancelled = False

    # Extract config
    ocr_model = pipeline_config.get("ocr_model", "paddleocr")
    correction_model = pipeline_config.get("correction_model", "skip")
    rag_model = pipeline_config.get("rag_model", "lancedb")
    llm_model = pipeline_config.get("llm_model", "gemini")
    ocr_variant = pipeline_config.get("ocr_model_variant")
    correction_variant = pipeline_config.get("correction_model_variant")
    llm_variant = pipeline_config.get("llm_model_variant")
    collection_names_override = pipeline_config.get("collection_names")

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
                    "progress": {"current": len(completed), "total": total, "processing_files": list(processing)},
                }
                job.updated_at = datetime.now(UTC)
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
                    from src.backend.services.pipeline import Pipeline

                    pipe = Pipeline.from_model_ids(
                        ocr_model=ocr_model,
                        correction_model=correction_model,
                        rag_model=rag_model,
                        llm_model=llm_model,
                        api_keys=pipeline_config.get("api_keys", {}),
                        ocr_model_variant=ocr_variant,
                        correction_model_variant=correction_variant,
                        llm_model_variant=llm_variant,
                    )

                    if collection_names_override is not None:
                        user_cols = collection_names_override
                    else:
                        user_cols = get_user_collection_names(user_id)

                    pipeline_result = await pipe.run(image_input=image_bytes, prompt=prompt, collection_names=user_cols)

                    # Save result locally (common for both paths)
                    translation_id = save_pipeline_result(
                        user_id=user_id,
                        image_name=filename,
                        image_data=image_bytes,
                        pipeline_result=pipeline_result,
                        prompt=prompt,
                        ocr_model=ocr_variant or ocr_model,
                        correction_model=correction_model,
                        rag_model=rag_model,
                        llm_model=llm_variant or llm_model,
                    )

                    result_item = {"filename": filename, "translation_id": translation_id, "status": "completed"}
                    completed_results.append(result_item)

                except Exception as e:
                    logger.error(f"Error processing {filename}: {e}")
                    completed_results.append({"filename": filename, "status": "failed", "error": str(e)})
                finally:
                    processing_files.discard(filename)
                    update_job_progress(completed_results, processing_files, len(files))

        # Run all tasks
        tasks = [process_single(i, f) for i, f in enumerate(files)]
        await asyncio.gather(*tasks)

        # Final update
        with get_session() as session:
            job = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
            if job:
                if job.status == "cancelled" or is_cancelled:
                    job.status = "cancelled"
                else:
                    job.status = "completed"

                # Only keep successful items in result list for simplicity, or all?
                # keeping all
                job.result_json = {
                    "items": completed_results,
                    "progress": {"current": len(completed_results), "total": len(files), "processing_files": []},
                }
                job.updated_at = datetime.now(UTC)
                session.commit()

    except asyncio.CancelledError:
        logger.info(f"Batch job {job_id} was cancelled by user")
        with get_session() as session:
            job = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
            if job:
                job.status = "cancelled"
                job.result_json = {
                    "items": completed_results,
                    "error": "Batch job cancelled by user",
                    "progress": {"current": len(completed_results), "total": len(files), "processing_files": []},
                }
                job.updated_at = datetime.now(UTC)
                session.commit()

    except Exception as e:
        logger.error(f"Job {job_id} failed: {e}")
        with get_session() as session:
            job = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
            if job:
                job.status = "failed"
                job.result_json = {"error": str(e)}
                session.commit()

    finally:
        from .pipeline import _running_tasks

        _running_tasks.pop(job_id, None)


@router.post("/batch")
async def create_batch_job(
    files: list[UploadFile] = File(...),
    prompt: str = Form(""),
    ocr_model: str = Form("paddleocr"),
    correction_model: str = Form("skip"),
    rag_model: str = Form("lancedb"),
    llm_model: str = Form("gemini"),
    ocr_model_variant: str | None = Form(None),
    correction_model_variant: str | None = Form(None),
    llm_model_variant: str | None = Form(None),
    collection_names: str | None = Form(None),
    request: Request = None,
    db: Session = Depends(get_db),
):
    """
    Create a batch processing job.
    Accepts multiple files and starts a background task (orchestrated locally, executed on Modal) to process them.
    """
    user_id = get_current_user_id_required(request)

    # Read all files to memory
    file_data = []
    for file in files:
        content = await file.read()
        file_data.append({"filename": file.filename, "content_b64": base64.b64encode(content).decode("utf-8")})

    # Create Job record
    job_id = uuid.uuid4()
    new_job = Job(
        id=job_id,
        user_id=user_id,
        status="queued",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
        result_json={},
    )
    db.add(new_job)
    db.commit()

    # Prepare pipeline config
    pipeline_config = build_pipeline_config(
        user_id,
        ocr_model=ocr_model,
        correction_model=correction_model,
        rag_model=rag_model,
        llm_model=llm_model,
        ocr_model_variant=ocr_model_variant,
        correction_model_variant=correction_model_variant,
        llm_model_variant=llm_model_variant,
        collection_names=collection_names,
    )

    # Start Background Task
    from .pipeline import _running_tasks

    job_id_str = str(job_id)
    task = asyncio.create_task(
        process_batch_background(
            job_id=job_id_str,
            user_id=user_id,
            files=file_data,
            prompt=prompt,
            pipeline_config=pipeline_config,
        )
    )
    _running_tasks[job_id_str] = task

    return {"job_id": job_id_str, "status": "queued", "message": "Batch job started"}


@router.get("/{job_id}")
async def get_job_status(job_id: str, request: Request, db: Session = Depends(get_db)):
    """
    Get the status of a specific job.
    """
    user_id = get_current_user_id(request)

    try:
        job_uuid = uuid.UUID(job_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID format") from None

    job = db.query(Job).filter(Job.id == job_uuid).first()

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    # Optional: Verify user owns the job
    if job.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to view this job")

    return {
        "id": str(job.id),
        "status": job.status,
        "created_at": job.created_at,
        "updated_at": job.updated_at,
        "result_json": job.result_json,
    }


@router.post("/{job_id}/cancel")
async def cancel_job(job_id: str, request: Request, db: Session = Depends(get_db)):
    """Cancel a running pipeline or batch job."""
    user_id = get_current_user_id_required(request)

    try:
        job_uuid = uuid.UUID(job_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID format") from None

    job = db.query(Job).filter(Job.id == job_uuid).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized")
    if job.status in ("completed", "failed", "cancelled"):
        raise HTTPException(status_code=400, detail=f"Job already {job.status}")

    from .pipeline import _running_tasks

    task = _running_tasks.get(job_id)
    if task and not task.done():
        task.cancel()
        return {"status": "cancelling", "message": "Cancellation requested"}
    else:
        # Task not found in registry (already finished or server restarted)
        job.status = "cancelled"
        db.commit()
        return {"status": "cancelled", "message": "Job marked as cancelled"}


@router.delete("/{job_id}")
async def delete_job(job_id: str, request: Request, db: Session = Depends(get_db)):
    """
    Hard-delete a job record permanently.
    Used from the Jobs dashboard for cleanup.
    """
    user_id = get_current_user_id(request)

    try:
        job_uuid = uuid.UUID(job_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID format") from None

    job = db.query(Job).filter(Job.id == job_uuid).first()

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if job.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to delete this job")

    db.delete(job)
    db.commit()
    return {"job_id": str(job.id), "status": "deleted", "message": "Job deleted successfully."}
