import asyncio
import json
from unittest.mock import patch
from uuid import uuid4

import pytest
from src.backend.db.users import create_or_update_user
from src.backend.routes.dependencies import create_access_token


def _auth_client(client, user_id):
    create_or_update_user(user_id=user_id, email=f"{user_id}@example.com")
    token = create_access_token({"sub": user_id, "email": f"{user_id}@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"
    return client


def test_get_models_unauthorized(client):
    res = client.get("/models")
    assert res.status_code == 200  # Public endpoint

    data = res.json()
    assert "ocr" in data
    assert "correction" in data
    assert "llm" in data
    assert "rag" in data


def test_start_pipeline_creates_job_and_dispatches(client, db_session):
    """Ensure pipeline /start creates a job and delegates actual work to background tasks."""
    user_id = "pipeline_starter"
    _auth_client(client, user_id)

    # Send form data matching the endpoint
    files = {"image": ("test_doc.png", b"fake_png_data", "image/png")}
    data = {
        "prompt": "Translate this to English",
        "ocr_model": "paddleocr",
        "correction_model": "qwen",
        "rag_model": "lancedb",
        "llm_model": "gemini",
        "collection_names": '["Latin Texts"]',
    }

    with (
        patch("src.backend.routes.pipeline.BackgroundTasks.add_task") as mock_add_task,
        patch("src.backend.routes.dependencies.get_user_api_keys_from_db", return_value={"gemini": "fake-key"}),
    ):
        res = client.post("/pipeline/start", data=data, files=files)

        assert res.status_code == 200
        res_data = res.json()

        assert res_data["status"] == "queued"
        job_id = res_data["job_id"]
        assert job_id is not None

        # Verify the background task was dispatched with the expected parameters
        assert mock_add_task.called
        kwargs = mock_add_task.call_args.kwargs
        assert kwargs["job_id"] == str(job_id)
        assert kwargs["user_id"] == user_id
        assert kwargs["image_bytes"] == b"fake_png_data"
        assert kwargs["prompt"] == "Translate this to English"

        # The pipeline config is built
        config = kwargs["pipeline_config"]
        assert config["ocr_model"] == "paddleocr"


class MockQueue:
    def __init__(self, events):
        self.events = events
        self.idx = 0

    async def get(self):
        if self.idx < len(self.events):
            e = self.events[self.idx]
            self.idx += 1
            return e
        # If we run out of events, wait indefinitely to mimic a slow process,
        # but the test should break early because of terminal states ("done", "error")
        await asyncio.sleep(10)
        return {"stage": "keepalive"}


def test_stream_pipeline_sse(client, db_session):
    """Test standard Server-Sent Event formatting bridging the Queue to HTTP chunking."""
    user_id = "sse_listener"
    _auth_client(client, user_id)

    job_id = str(uuid4())

    # Pre-feed our simulated Event Bus Queue with fake chunking events
    fake_events = [
        {"stage": "ocr", "status": "running"},
        {"stage": "ocr_chunk", "chunk": "Hello "},
        {"stage": "ocr_chunk", "chunk": "World"},
        {"stage": "done", "status": "completed", "result": {"translation": "Mock final"}},
    ]

    mock_queue = MockQueue(fake_events)
    with (
        patch("src.backend.routes.pipeline.event_bus.subscribe") as mock_subscribe,
        patch("src.backend.routes.pipeline.event_bus.unsubscribe") as mock_unsubscribe,
    ):
        mock_subscribe.return_value = mock_queue

        # Use TestClient with 'with' block to stream Server-Sent Events blocking-friendly
        with client.stream("GET", f"/pipeline/stream/{job_id}") as response:
            assert response.status_code == 200

            # Generator for reading line-delimited SSE blocks natively
            chunks = [c for c in response.iter_lines() if c.strip()]

            # SSE format strips out pure blank strings via iter_lines, leaving us with our exact payloads
            # We expect: 1 padding chunk + 4 data chunks
            assert len(chunks) == 5
            assert chunks[0].startswith(": xxxx")  # 2KB proxy padding
            assert chunks[1] == f"data: {json.dumps(fake_events[0])}"
            assert chunks[2] == f"data: {json.dumps(fake_events[1])}"
            assert chunks[3] == f"data: {json.dumps(fake_events[2])}"
            assert chunks[4] == f"data: {json.dumps(fake_events[3])}"

        assert mock_unsubscribe.called


def test_stream_pipeline_unauthorized(client):
    res = client.get(f"/pipeline/stream/{uuid4()}")
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_process_pipeline_background_success(db_session):
    from datetime import UTC, datetime

    from src.backend.db.base import get_session
    from src.backend.db.models import Job
    from src.backend.routes.pipeline import process_pipeline_background

    user_id = str(uuid4())
    create_or_update_user(user_id=user_id, email="run@test.com")

    job_id = uuid4()
    with get_session() as session:
        job = Job(
            id=job_id, user_id=user_id, status="queued", created_at=datetime.now(UTC), updated_at=datetime.now(UTC)
        )
        session.add(job)
        session.commit()

    class MockPipeline:
        async def stream(self, image_input, prompt, collection_names):
            yield {"stage": "ocr", "status": "completed", "result": "OCR text"}
            yield {"stage": "correction", "status": "completed", "result": "Correction text"}
            yield {"stage": "rag", "status": "completed", "result": "Ctx"}
            # Mock structure payload for LLM stage capturing `dict` vs `str` conditional mapping
            yield {"stage": "llm", "status": "completed", "result": {"translation": "Mock Trans", "note": "Mock Note"}}
            yield {"stage": "done", "status": "completed", "result": {"final": "mock"}}

    config = {"ocr_model": "paddleocr"}
    with (
        patch("src.backend.routes.pipeline.Pipeline.from_model_ids", return_value=MockPipeline()),
        patch("src.backend.routes.pipeline.save_pipeline_result", return_value=str(uuid4())) as mock_save,
        patch("src.backend.routes.pipeline.get_user_collection_names", return_value=["mock_collection"]),
    ):
        await process_pipeline_background(
            job_id=str(job_id),
            user_id=user_id,
            image_bytes=b"fake",
            image_name="img.png",
            prompt="p",
            pipeline_config=config,
        )
        assert mock_save.called

        with get_session() as session:
            job = session.query(Job).filter(Job.id == job_id).first()
            assert job.status == "completed"
            assert job.result_json["pipeline_result"] == {"final": "mock"}


@pytest.mark.asyncio
async def test_process_pipeline_background_error(db_session):
    from datetime import UTC, datetime

    from src.backend.db.base import get_session
    from src.backend.db.models import Job
    from src.backend.routes.pipeline import process_pipeline_background

    user_id = str(uuid4())
    create_or_update_user(user_id=user_id, email="err@test.com")

    job_id = uuid4()
    with get_session() as session:
        job = Job(
            id=job_id, user_id=user_id, status="queued", created_at=datetime.now(UTC), updated_at=datetime.now(UTC)
        )
        session.add(job)
        session.commit()

    class MockErrorPipeline:
        async def stream(self, image_input, prompt, collection_names):
            yield {"stage": "ocr", "status": "running"}
            yield {"stage": "error", "status": "error", "message": "Simulated exception failure"}

    config = {}
    with patch("src.backend.routes.pipeline.Pipeline.from_model_ids", return_value=MockErrorPipeline()):
        await process_pipeline_background(str(job_id), user_id, b"fake", "img.png", "p", config)

        with get_session() as session:
            job = session.query(Job).filter(Job.id == job_id).first()
            assert job.status == "failed"
            assert "Simulated exception failure" in job.result_json.get("error", "")
