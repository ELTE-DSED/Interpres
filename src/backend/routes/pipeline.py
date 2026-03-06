"""
Pipeline execution endpoints.
"""

import asyncio
import json
import logging
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from src.backend.db.base import get_db, get_session
from src.backend.db.models import Job
from src.backend.services import event_bus
from src.backend.services.models import get_available_models
from src.backend.services.pipeline import Pipeline, save_pipeline_result
from src.backend.services.rag_services import get_user_collection_names

from .dependencies import build_pipeline_config, get_current_user_id, get_current_user_id_required
from .schemas import ModelsResponse

logger = logging.getLogger(__name__)

router = APIRouter()

# Module-level registry of running asyncio.Tasks, keyed by job_id
_running_tasks: dict[str, asyncio.Task] = {}


@router.get("/models", response_model=ModelsResponse)
async def get_models():
    """Get all available models for each pipeline stage."""
    models = get_available_models()
    return ModelsResponse(ocr=models["ocr"], correction=models["correction"], llm=models["llm"], rag=models["rag"])


def _update_job(job_id: str, mutate):
    """Fetch a Job by ID in a new session, apply `mutate(job)`, and commit."""
    with get_session() as session:
        job = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
        if not job:
            return
        mutate(job)
        job.updated_at = datetime.now(UTC)
        session.commit()


async def process_pipeline_background(
    job_id: str, user_id: str, image_bytes: bytes, image_name: str, prompt: str, pipeline_config: dict
):
    logger.info(f"Starting background pipeline job {job_id}")

    _update_job(job_id, lambda j: setattr(j, "status", "processing"))

    try:
        ocr_model = pipeline_config.get("ocr_model", "paddleocr")
        correction_model = pipeline_config.get("correction_model", "skip")
        rag_model = pipeline_config.get("rag_model", "lancedb")
        llm_model = pipeline_config.get("llm_model", "gemini")
        ocr_variant = pipeline_config.get("ocr_model_variant")
        correction_variant = pipeline_config.get("correction_model_variant")
        llm_variant = pipeline_config.get("llm_model_variant")
        api_keys = pipeline_config.get("api_keys", {})
        collection_names_override = pipeline_config.get("collection_names")

        pipeline = Pipeline.from_model_ids(
            ocr_model=ocr_model,
            correction_model=correction_model,
            rag_model=rag_model,
            llm_model=llm_model,
            api_keys=api_keys,
            ocr_model_variant=ocr_variant,
            correction_model_variant=correction_variant,
            llm_model_variant=llm_variant,
        )

        collection_names = None
        if user_id and rag_model == "lancedb":
            if collection_names_override is not None:
                collection_names = collection_names_override
            else:
                collection_names = get_user_collection_names(user_id)

        pipeline_status = {"ocr": "idle", "correction": "idle", "rag": "idle", "llm": "idle"}
        partial_results = {}
        final_result = None

        async for event in pipeline.stream(image_input=image_bytes, prompt=prompt, collection_names=collection_names):
            stage = event.get("stage")
            status = event.get("status")
            result_payload = event.get("result")

            # Broadcast to any SSE subscribers
            event_bus.publish(job_id, event)

            if stage in pipeline_status and status:
                pipeline_status[stage] = status
                if status in ["completed", "skipped", "error"] and result_payload is not None:
                    if stage == "ocr":
                        partial_results["ocr_text"] = result_payload
                    elif stage == "correction":
                        partial_results["corrected_text"] = result_payload
                    elif stage == "rag":
                        partial_results["rag_context"] = result_payload
                    elif stage == "llm":
                        if isinstance(result_payload, dict):
                            partial_results["translation"] = result_payload.get("translation")
                            partial_results["note"] = result_payload.get("note")
                        else:
                            partial_results["translation"] = result_payload

                # Update job state in DB on major stage transitions
                def _update_progress(j):
                    current = dict(j.result_json or {})
                    current["pipeline_status"] = pipeline_status
                    current["partial_results"] = partial_results
                    j.result_json = current

                _update_job(job_id, _update_progress)

            if stage == "done":
                final_result = result_payload
            elif status == "error":
                error_msg = event.get("message") or result_payload or "Pipeline failed"
                raise RuntimeError(str(error_msg))

        if not final_result:
            raise RuntimeError("Pipeline finished without returning a result.")

        translation_id = None
        if user_id and final_result:
            translation_id = save_pipeline_result(
                user_id=user_id,
                image_name=image_name,
                image_data=image_bytes,
                pipeline_result=final_result,
                prompt=prompt,
                ocr_model=ocr_variant or ocr_model,
                correction_model=correction_model,
                rag_model=rag_model,
                llm_model=llm_variant or llm_model,
            )

        def _mark_completed(j):
            j.status = "completed"
            current = dict(j.result_json or {})
            current["pipeline_result"] = final_result
            current["translation_id"] = translation_id
            for k in pipeline_status:
                if current.get("pipeline_status", {}).get(k) not in ["skipped", "error"]:
                    current.setdefault("pipeline_status", {})[k] = "completed"
            j.result_json = current

        _update_job(job_id, _mark_completed)

        # Publish saved event (done was already published via the stream loop above)
        event_bus.publish(job_id, {"stage": "saved", "translation_id": translation_id})

    except asyncio.CancelledError:
        logger.info(f"Job {job_id} was cancelled")
        event_bus.publish(job_id, {"stage": "error", "status": "error", "message": "Pipeline cancelled by user"})

        def _mark_cancelled(j):
            j.status = "cancelled"
            current = dict(j.result_json or {})
            current["error"] = "Pipeline cancelled by user"
            ps = current.get("pipeline_status", {})
            for stage in ("ocr", "correction", "rag", "llm"):
                if ps.get(stage) not in ("completed", "skipped", "error"):
                    ps[stage] = "cancelled"
            current["pipeline_status"] = ps
            j.result_json = current

        _update_job(job_id, _mark_cancelled)

    except Exception as e:
        logger.error(f"Job {job_id} failed: {e}")
        error_msg = str(e)
        event_bus.publish(job_id, {"stage": "error", "message": error_msg})

        def _mark_failed(j):
            j.status = "failed"
            current = dict(j.result_json or {})
            current["error"] = error_msg
            # Mark any non-terminal pipeline stages as error
            ps = current.get("pipeline_status", {})
            for stage in ("ocr", "correction", "rag", "llm"):
                if ps.get(stage) not in ("completed", "skipped", "error"):
                    ps[stage] = "error"
            current["pipeline_status"] = ps
            j.result_json = current

        _update_job(job_id, _mark_failed)

    finally:
        _running_tasks.pop(job_id, None)
        event_bus.cleanup(job_id)


@router.post("/pipeline/start")
async def start_pipeline(
    db: Session = Depends(get_db),
    prompt: str = Form(""),
    image: UploadFile = File(...),
    ocr_model: str = Form("paddleocr"),
    correction_model: str = Form("skip"),
    rag_model: str = Form("lancedb"),
    llm_model: str = Form("gemini"),
    ocr_model_variant: str | None = Form(None),
    correction_model_variant: str | None = Form(None),
    llm_model_variant: str | None = Form(None),
    collection_names: str | None = Form(None),
    request: Request = None,
):
    """Start the pipeline as a background job and immediately return the job ID."""
    user_id = get_current_user_id_required(request)

    image_name = image.filename or "uploaded_image"
    image_bytes = await image.read()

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

    job_id_str = str(job_id)
    task = asyncio.create_task(
        process_pipeline_background(
            job_id=job_id_str,
            user_id=user_id,
            image_bytes=image_bytes,
            image_name=image_name,
            prompt=prompt,
            pipeline_config=pipeline_config,
        )
    )
    _running_tasks[job_id_str] = task

    return {"job_id": job_id_str, "status": "queued", "message": "Pipeline background job started"}


@router.get("/pipeline/stream/{job_id}")
async def stream_pipeline(job_id: str, request: Request):
    """SSE endpoint to stream pipeline events for a running job.

    Reads from the in-memory event bus. Safe to disconnect and reconnect;
    the pipeline keeps running in the background regardless.
    """
    user_id = get_current_user_id(request)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    async def sse_reader():
        queue = event_bus.subscribe(job_id)
        try:
            # Send 2KB padding string to bypass initial reverse proxy (Envoy/Cloudflare) sniffing/buffering
            yield f": {'x' * 2048}\n\n"

            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=5)
                except TimeoutError:
                    # No event received — check if the job already finished
                    # (race condition: events published before SSE subscribed)
                    with get_session() as session:
                        existing = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
                        if existing and existing.status == "failed":
                            error_msg = (existing.result_json or {}).get("error", "Pipeline failed")
                            yield f"data: {json.dumps({'stage': 'error', 'status': 'error', 'message': error_msg})}\n\n"
                            break
                        elif existing and existing.status == "completed":
                            result = (existing.result_json or {}).get("pipeline_result", {})
                            yield f"data: {json.dumps({'stage': 'done', 'status': 'completed', 'result': result})}\n\n"
                            break
                    # Job still running — send keepalive comment
                    yield ": keepalive\n\n"
                    continue

                yield f"data: {json.dumps(event)}\n\n"

                # Stop streaming after terminal events
                stage = event.get("stage")
                if stage in ("done", "error", "saved"):
                    break
        except asyncio.CancelledError:
            pass  # Client disconnected — pipeline continues in background
        finally:
            event_bus.unsubscribe(job_id, queue)

    return StreamingResponse(
        sse_reader(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "Content-Type": "text/event-stream",
        },
    )
