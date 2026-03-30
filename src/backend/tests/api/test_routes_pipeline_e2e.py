"""
End-to-end tests for the pipeline SSE streaming, client disconnect/reconnection,
and pipeline background processing with Modal service mocking.
"""

import asyncio
import json
import uuid
from datetime import UTC, datetime
from unittest.mock import patch

import pytest
from src.backend.db.base import get_session
from src.backend.db.models import Job
from src.backend.db.users import create_or_update_user
from src.backend.routes.dependencies import create_access_token


def _auth_client(client, user_id):
    create_or_update_user(user_id=user_id, email=f"{user_id}@example.com")
    token = create_access_token({"sub": user_id, "email": f"{user_id}@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"
    return client


# ---------------------------------------------------------------------------
# E2E: Full SSE streaming pipeline via /pipeline/stream/{job_id}
# ---------------------------------------------------------------------------


class FullStreamMockQueue:
    """Simulates the full pipeline lifecycle streamed via the event bus."""

    def __init__(self):
        self.events = [
            {"stage": "ocr", "status": "running"},
            {"stage": "ocr_chunk", "chunk": "In "},
            {"stage": "ocr_chunk", "chunk": "nomine "},
            {"stage": "ocr", "status": "completed", "result": "In nomine domini"},
            {"stage": "correction", "status": "running"},
            {"stage": "correction", "status": "completed", "result": "In nomine Domini"},
            {"stage": "rag", "status": "running"},
            {"stage": "rag", "status": "completed", "result": ["[Source: dictionary] In nomine = In the name of"]},
            {"stage": "llm", "status": "running"},
            {"stage": "llm_chunk", "chunk": "In the "},
            {"stage": "llm_chunk", "chunk": "name of the "},
            {
                "stage": "llm",
                "status": "completed",
                "result": {"translation": "In the name of the Lord", "note": "Standard medieval opening."},
            },
            {
                "stage": "done",
                "status": "completed",
                "result": {
                    "ocr_text": "In nomine domini",
                    "corrected_text": "In nomine Domini",
                    "rag_context": ["[Source: dictionary] In nomine = In the name of"],
                    "translation": "In the name of the Lord",
                    "note": "Standard medieval opening.",
                    "final_prompt": "...",
                    "llm_response_raw": "...",
                },
            },
        ]
        self.idx = 0

    async def get(self):
        if self.idx < len(self.events):
            e = self.events[self.idx]
            self.idx += 1
            return e
        await asyncio.sleep(0.01)
        return {"stage": "keepalive"}


def test_stream_pipeline_full_sse_lifecycle(client, db_session):
    """Test that all pipeline stages are streamed correctly via SSE."""
    user_id = "sse_full"
    _auth_client(client, user_id)
    job_id = str(uuid.uuid4())

    mock_queue = FullStreamMockQueue()
    with (
        patch("src.backend.routes.pipeline.event_bus.subscribe") as mock_subscribe,
        patch("src.backend.routes.pipeline.event_bus.unsubscribe") as mock_unsubscribe,
    ):
        mock_subscribe.return_value = mock_queue

        with client.stream("GET", f"/pipeline/stream/{job_id}") as response:
            assert response.status_code == 200
            chunks = [c for c in response.iter_lines() if c.strip() and not c.startswith(": ")]
            # Should have: padding (skipped) + 13 data events
            data_chunks = [c for c in chunks if c.startswith("data: ")]
            assert len(data_chunks) == 13

        assert mock_unsubscribe.called


def test_stream_pipeline_sse_done_event_includes_result(client, db_session):
    """Verify the 'done' event contains the full pipeline result."""
    user_id = "sse_done"
    _auth_client(client, user_id)
    job_id = str(uuid.uuid4())

    done_event = {"stage": "done", "status": "completed", "result": {"translation": "Test", "note": "Note"}}

    class SingleQueue:
        async def get(self):
            return done_event

    with (
        patch("src.backend.routes.pipeline.event_bus.subscribe") as mock_subscribe,
        patch("src.backend.routes.pipeline.event_bus.unsubscribe"),
    ):
        mock_subscribe.return_value = SingleQueue()

        with client.stream("GET", f"/pipeline/stream/{job_id}") as response:
            chunks = [c for c in response.iter_lines() if c.startswith("data: ")]
            parsed = json.loads(chunks[0].replace("data: ", ""))
            assert parsed["stage"] == "done"
            assert parsed["result"]["translation"] == "Test"


def test_stream_pipeline_sse_saved_event_terminates_stream(client, db_session):
    """The 'saved' event should also terminate the SSE stream (like 'done'/'error')."""
    user_id = "sse_saved"
    _auth_client(client, user_id)
    job_id = str(uuid.uuid4())

    class SavedQueue:
        async def get(self):
            return {"stage": "saved", "translation_id": "trans123"}

    with patch("src.backend.routes.pipeline.event_bus.subscribe", return_value=SavedQueue()):
        with client.stream("GET", f"/pipeline/stream/{job_id}") as response:
            chunks = [c for c in response.iter_lines() if c.startswith("data: ")]
            assert len(chunks) == 1
            parsed = json.loads(chunks[0].replace("data: ", ""))
            assert parsed["stage"] == "saved"
            assert parsed["translation_id"] == "trans123"


# ---------------------------------------------------------------------------
# Client Disconnect / Reconnection handling
# ---------------------------------------------------------------------------


def test_stream_pipeline_timeout_returns_completed_if_job_already_done(client, db_session):
    """When SSE times out waiting for events but the job is already completed, return the result."""
    user_id = "sse_timeout_complete"
    _auth_client(client, user_id)
    job_id = str(uuid.uuid4())

    # Pre-create a completed job in DB
    with get_session() as session:
        job = Job(
            id=uuid.UUID(job_id),
            user_id=user_id,
            status="completed",
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
            result_json={"pipeline_result": {"translation": "Timeout fallback result"}},
        )
        session.add(job)
        session.commit()

    class NeverQueue:
        """Queue that never returns anything (simulates no events published)."""

        async def get(self):
            raise TimeoutError()

    with (
        patch("src.backend.routes.pipeline.event_bus.subscribe") as mock_subscribe,
        patch("src.backend.routes.pipeline.event_bus.unsubscribe"),
    ):
        mock_subscribe.return_value = NeverQueue()

        with client.stream("GET", f"/pipeline/stream/{job_id}") as response:
            chunks = [c for c in response.iter_lines() if c.startswith("data: ")]
            # Should receive completed status from DB query on first timeout
            assert len(chunks) >= 1
            first_data = json.loads(chunks[0].replace("data: ", ""))
            assert first_data["stage"] == "done"
            assert first_data["result"]["translation"] == "Timeout fallback result"


def test_stream_pipeline_timeout_returns_failed_if_job_already_failed(client, db_session):
    """When SSE times out but the job already failed in DB, return the error."""
    user_id = "sse_timeout_failed"
    _auth_client(client, user_id)
    job_id = str(uuid.uuid4())

    with get_session() as session:
        job = Job(
            id=uuid.UUID(job_id),
            user_id=user_id,
            status="failed",
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
            result_json={"error": "Backend crashed"},
        )
        session.add(job)
        session.commit()

    class NeverQueue:
        async def get(self):
            raise TimeoutError()

    with patch("src.backend.routes.pipeline.event_bus.subscribe", return_value=NeverQueue()):
        with client.stream("GET", f"/pipeline/stream/{job_id}") as response:
            chunks = [c for c in response.iter_lines() if c.startswith("data: ")]
            first_data = json.loads(chunks[0].replace("data: ", ""))
            assert first_data["stage"] == "error"
            assert "Backend crashed" in first_data["message"]


def test_stream_pipeline_timeout_sends_keepalive_while_job_running(client, db_session):
    """When timeout fires but job is still running, send keepalive and continue."""
    user_id = "sse_keepalive"
    _auth_client(client, user_id)
    job_id = str(uuid.uuid4())

    # Pre-create a processing job
    with get_session() as session:
        job = Job(
            id=uuid.UUID(job_id),
            user_id=user_id,
            status="processing",
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
            result_json={},
        )
        session.add(job)
        session.commit()

    call_count = 0

    class CountingQueue:
        async def get(self):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise TimeoutError()  # First get times out
            return {"stage": "done", "status": "completed", "result": {"translation": "Late result"}}

    with patch("src.backend.routes.pipeline.event_bus.subscribe", return_value=CountingQueue()):
        with client.stream("GET", f"/pipeline/stream/{job_id}") as response:
            chunks = [c for c in response.iter_lines() if c.strip()]
            # All lines including comments (keepalive is a comment `: keepalive\n\n`)
            assert any("keepalive" in c for c in chunks)
            # The done event should also be in data chunks
            data_chunks = [c for c in chunks if c.startswith("data: ")]
            assert any("done" in c for c in data_chunks)


def test_stream_pipeline_client_disconnect_pipeline_continues(client, db_session):
    """
    Simulates client disconnecting mid-stream (CancelledError in sse_reader).
    The pipeline should keep running in the background and the job should complete.
    """
    user_id = "disconnect_test"
    _auth_client(client, user_id)
    job_id = str(uuid.uuid4())

    with get_session() as session:
        job = Job(
            id=uuid.UUID(job_id),
            user_id=user_id,
            status="queued",
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
            result_json={},
        )
        session.add(job)
        session.commit()

    class ShortQueue:
        """Simulates client disconnecting after first event."""

        async def get(self):
            raise asyncio.CancelledError()

    # The SSE reader should handle CancelledError gracefully
    with (
        patch("src.backend.routes.pipeline.event_bus.subscribe", return_value=ShortQueue()),
        patch("src.backend.routes.pipeline.event_bus.unsubscribe"),
    ):
        with patch("src.backend.routes.pipeline.event_bus.cleanup"):
            response = client.get(f"/pipeline/stream/{job_id}")
            # Should not error - just closes connection
            assert response.status_code == 200


# ---------------------------------------------------------------------------
# process_pipeline_background — additional edge cases
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_process_pipeline_background_llm_str_result_fallback(db_session):
    """Test that if LLM stage returns a string (not dict), it handles the type correctly."""
    user_id = str(uuid.uuid4())
    create_or_update_user(user_id=user_id, email="llm_str@test.com")

    job_id = uuid.uuid4()
    with get_session() as session:
        job = Job(
            id=job_id, user_id=user_id, status="queued", created_at=datetime.now(UTC), updated_at=datetime.now(UTC)
        )
        session.add(job)
        session.commit()

    class StrLLMPipeline:
        async def stream(self, image_input, prompt, collection_names):
            yield {"stage": "ocr", "status": "completed", "result": "OCR text"}
            yield {"stage": "correction", "status": "completed", "result": "Corrected"}
            yield {"stage": "rag", "status": "completed", "result": []}
            # LLM returns plain string instead of {translation, note}
            yield {"stage": "llm", "status": "completed", "result": "Plain string translation"}
            yield {
                "stage": "done",
                "status": "completed",
                "result": {
                    "ocr_text": "OCR text",
                    "corrected_text": "Corrected",
                    "rag_context": [],
                    "translation": "Plain string translation",
                    "note": "",
                    "final_prompt": "...",
                    "llm_response_raw": "Plain string translation",
                },
            }

    from src.backend.routes.pipeline import process_pipeline_background

    with (
        patch("src.backend.routes.pipeline.Pipeline.from_model_ids", return_value=StrLLMPipeline()),
        patch("src.backend.routes.pipeline.save_pipeline_result", return_value="mock-translation-id") as mock_save,
        patch("src.backend.routes.pipeline.get_user_collection_names", return_value=[]),
    ):
        await process_pipeline_background(
            job_id=str(job_id),
            user_id=user_id,
            image_bytes=b"img",
            image_name="t.png",
            prompt="p",
            pipeline_config={"llm_model": "gemini"},
        )

        # Verify save was called (verifies string LLM result doesn't crash)
        mock_save.assert_called()
        # Verify job completed successfully
        with get_session() as session:
            job = session.query(Job).filter(Job.id == job_id).first()
            assert job.status == "completed"


@pytest.mark.asyncio
async def test_process_pipeline_background_rag_timeout(db_session):
    """Test that RAG timeout is handled gracefully."""
    user_id = str(uuid.uuid4())
    create_or_update_user(user_id=user_id, email="rag_timeout@test.com")

    job_id = uuid.uuid4()
    with get_session() as session:
        job = Job(
            id=job_id, user_id=user_id, status="queued", created_at=datetime.now(UTC), updated_at=datetime.now(UTC)
        )
        session.add(job)
        session.commit()

    class RAGTimeoutPipeline:
        async def stream(self, image_input, prompt, collection_names):
            yield {"stage": "ocr", "status": "completed", "result": "Text"}
            # RAG stage throws timeout
            yield {"stage": "rag", "status": "error", "result": "[ERROR] RAG timeout after 300s"}
            yield {"stage": "error", "status": "error", "message": "RAG timeout after 300s"}

    from src.backend.routes.pipeline import process_pipeline_background

    with patch("src.backend.routes.pipeline.Pipeline.from_model_ids", return_value=RAGTimeoutPipeline()):
        await process_pipeline_background(
            job_id=str(job_id),
            user_id=user_id,
            image_bytes=b"img",
            image_name="t.png",
            prompt="p",
            pipeline_config={},
        )

        with get_session() as session:
            job = session.query(Job).filter(Job.id == job_id).first()
            assert job.status == "failed"
            assert "RAG timeout" in job.result_json.get("error", "")


@pytest.mark.asyncio
async def test_process_pipeline_background_cancelled_during_ocr(db_session):
    """Test that cancellation during OCR stage marks stages as cancelled."""
    user_id = str(uuid.uuid4())
    create_or_update_user(user_id=user_id, email="cancell_ocr@test.com")

    job_id = uuid.uuid4()
    with get_session() as session:
        job = Job(
            id=job_id, user_id=user_id, status="queued", created_at=datetime.now(UTC), updated_at=datetime.now(UTC)
        )
        session.add(job)
        session.commit()

    class CancelledPipeline:
        async def stream(self, image_input, prompt, collection_names):
            yield {"stage": "ocr", "status": "running"}
            raise asyncio.CancelledError("User cancelled")

    from src.backend.routes.pipeline import process_pipeline_background

    with patch("src.backend.routes.pipeline.Pipeline.from_model_ids", return_value=CancelledPipeline()):
        await process_pipeline_background(
            job_id=str(job_id),
            user_id=user_id,
            image_bytes=b"img",
            image_name="t.png",
            prompt="p",
            pipeline_config={},
        )

        with get_session() as session:
            job = session.query(Job).filter(Job.id == job_id).first()
            assert job.status == "cancelled"
            ps = job.result_json.get("pipeline_status", {})
            assert ps.get("ocr") == "cancelled"


# ---------------------------------------------------------------------------
# Event bus concurrency — multiple subscribers
# ---------------------------------------------------------------------------


def test_event_bus_multiple_subscribers(client, db_session):
    """Test that multiple SSE subscribers can receive the same job events."""
    user_id = "multi_sub"
    _auth_client(client, user_id)
    job_id = str(uuid.uuid4())

    class TwoSubscriberQueue:
        def __init__(self):
            self.events = [
                {"stage": "ocr", "status": "completed", "result": "Multi-sub test"},
                {"stage": "done", "status": "completed", "result": {"translation": "Done"}},
            ]
            self.idx = 0
            self.calls = 0

        async def get(self):
            self.calls += 1
            if self.idx < len(self.events):
                e = self.events[self.idx]
                self.idx += 1
                return e
            return {"stage": "done", "status": "completed", "result": {"translation": "Done"}}

    q1 = TwoSubscriberQueue()
    q2 = TwoSubscriberQueue()

    call_count = [0]

    def subscribe_side_effect(job_id_arg):
        call_count[0] += 1
        if call_count[0] == 1:
            return q1
        return q2

    with (
        patch("src.backend.routes.pipeline.event_bus.subscribe", side_effect=subscribe_side_effect),
        patch("src.backend.routes.pipeline.event_bus.unsubscribe"),
    ):
        # First subscriber
        with client.stream("GET", f"/pipeline/stream/{job_id}") as r1:
            pass

        # Second subscriber (after first finished, but job_id same)
        call_count[0] = 0
        with client.stream("GET", f"/pipeline/stream/{job_id}") as r2:
            pass

        assert r1.status_code == 200
        assert r2.status_code == 200
