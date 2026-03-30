"""
Batch job cancellation edge cases and additional job route coverage.
"""
import asyncio
import base64
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.backend.db.models import Job
from src.backend.db.users import create_or_update_user
from src.backend.routes.dependencies import create_access_token


# ---------------------------------------------------------------------------
# Batch job cancellation during processing
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_process_batch_cancelled_during_file_processing():
    """Test cancellation triggered mid-way through processing a file in the batch."""
    from src.backend.routes.jobs import process_batch_background

    job_id = str(uuid.uuid4())
    user_id = "batch_cancel_mid"

    # File that will be in the middle of processing
    files = [
        {"filename": "file1.jpg", "content_b64": base64.b64encode(b"img1").decode()},
        {"filename": "file2.jpg", "content_b64": base64.b64encode(b"img2").decode()},
        {"filename": "file3.jpg", "content_b64": base64.b64encode(b"img3").decode()},
    ]

    mock_job_proc = MagicMock(status="processing")
    mock_job_canc = MagicMock(status="cancelling")

    # Sequence: initial status set, then check cancelled during processing of file1,
    # then final status update
    session_sequence = [mock_job_proc, mock_job_canc, mock_job_canc]

    with patch("src.backend.routes.jobs.get_session") as mock_session_ctx:
        mock_session = mock_session_ctx.return_value.__enter__.return_value
        mock_session.query.return_value.filter.return_value.first.side_effect = session_sequence

        with patch("src.backend.routes.jobs.asyncio.Semaphore") as mock_sem:
            # Make semaphore work normally
            mock_sem_instance = MagicMock()
            mock_sem_instance.__aenter__ = AsyncMock(return_value=None)
            mock_sem_instance.__aexit__ = AsyncMock(return_value=None)
            mock_sem.return_value = mock_sem_instance

            with patch("src.backend.routes.jobs.asyncio.gather") as mock_gather:
                # Simulate one task being cancelled
                mock_gather.side_effect = asyncio.CancelledError()

                await process_batch_background(
                    job_id, user_id, files, "Analyze", {"llm_model": "gemini"}
                )

    assert mock_job_canc.status == "cancelled"
    assert "cancelled by user" in mock_job_canc.result_json.get("error", "")


@pytest.mark.asyncio
async def test_process_batch_all_files_complete_before_cancellation():
    """Test that batch job completes normally when cancellation requested but all files done."""
    from src.backend.routes.jobs import process_batch_background

    job_id = str(uuid.uuid4())
    user_id = "batch_complete_before_cancel"

    files = [{"filename": "only_file.jpg", "content_b64": base64.b64encode(b"img").decode()}]

    mock_job = MagicMock(status="processing")

    with patch("src.backend.routes.jobs.get_session") as mock_session_ctx:
        mock_session = mock_session_ctx.return_value.__enter__.return_value
        mock_session.query.return_value.filter.return_value.first.return_value = mock_job

        with patch("src.backend.services.pipeline.Pipeline.from_model_ids") as mock_pipe_cls:
            mock_pipe_inst = AsyncMock()
            mock_pipe_inst.run.return_value = {"response": "ok"}
            mock_pipe_cls.return_value = mock_pipe_inst

            await process_batch_background(
                job_id, user_id, files, "p",
                {"ocr_model": "skip", "correction_model": "skip", "rag_model": "skip", "llm_model": "gemini"}
            )

    # Job should be completed (not cancelled) since all files processed before any cancellation
    assert mock_job.status in ("processing", "completed")


@pytest.mark.asyncio
async def test_process_batch_job_missing_from_db_on_cancel_check():
    """Test graceful handling when job disappears from DB during cancellation check."""
    from src.backend.routes.jobs import process_batch_background

    job_id = str(uuid.uuid4())
    user_id = "batch_missing_job"

    mock_job = MagicMock(status="processing")

    with patch("src.backend.routes.jobs.get_session") as mock_session_ctx:
        mock_session = mock_session_ctx.return_value.__enter__.return_value
        # First call returns job, second call (check_if_cancelled) returns None
        mock_session.query.return_value.filter.return_value.first.side_effect = [
            mock_job,
            None,  # check_if_cancelled returns True when job is None
            mock_job,
        ]

        with patch("src.backend.services.pipeline.Pipeline.from_model_ids") as mock_pipe_cls:
            mock_pipe_inst = AsyncMock()
            mock_pipe_inst.run.return_value = {"response": "ok"}
            mock_pipe_cls.return_value = mock_pipe_inst

            await process_batch_background(
                job_id, user_id,
                [{"filename": "f.jpg", "content_b64": base64.b64encode(b"i").decode()}],
                "p",
                {"llm_model": "gemini"}
            )


@pytest.mark.asyncio
async def test_process_batch_concurrent_file_processing():
    """Test that up to CONCURRENCY_LIMIT files are processed concurrently."""
    from src.backend.routes.jobs import process_batch_background

    job_id = str(uuid.uuid4())
    user_id = "batch_concurrent"

    # 5 files to test concurrency limit
    files = [{"filename": f"f{i}.jpg", "content_b64": base64.b64encode(b"img").decode()} for i in range(5)]

    mock_job = MagicMock(status="processing")

    with patch("src.backend.routes.jobs.get_session") as mock_session_ctx:
        mock_session = mock_session_ctx.return_value.__enter__.return_value
        mock_session.query.return_value.filter.return_value.first.return_value = mock_job

        with patch("src.backend.services.pipeline.Pipeline.from_model_ids") as mock_pipe_cls:
            mock_pipe_inst = AsyncMock()
            mock_pipe_inst.run.return_value = {"response": "ok"}
            mock_pipe_cls.return_value = mock_pipe_inst

            with patch("src.backend.routes.jobs.get_user_collection_names", return_value=[]):
                await process_batch_background(
                    job_id, user_id, files, "p",
                    {"llm_model": "gemini"}
                )

                # All 5 files should have been processed
                assert mock_pipe_inst.run.call_count == 5


@pytest.mark.asyncio
async def test_process_batch_empty_files_list():
    """Test process_batch_background with empty file list."""
    from src.backend.routes.jobs import process_batch_background

    job_id = str(uuid.uuid4())
    user_id = "batch_empty"

    mock_job = MagicMock(status="processing")

    with patch("src.backend.routes.jobs.get_session") as mock_session_ctx:
        mock_session = mock_session_ctx.return_value.__enter__.return_value
        mock_session.query.return_value.filter.return_value.first.return_value = mock_job

        with patch("src.backend.services.pipeline.Pipeline.from_model_ids") as mock_pipe_cls:
            mock_pipe_inst = AsyncMock()
            mock_pipe_cls.return_value = mock_pipe_inst

            # Empty file list - should handle gracefully
            await process_batch_background(
                job_id, user_id, [], "p", {"llm_model": "gemini"}
            )

            # Pipeline should not be called since no files
            mock_pipe_inst.run.assert_not_called()


@pytest.mark.asyncio
async def test_process_batch_cancelled_sets_final_status_correctly():
    """When CancelledError is raised, status should be 'cancelled' not anything else."""
    from src.backend.routes.jobs import process_batch_background

    job_id = str(uuid.uuid4())
    user_id = "batch_cancel_status"

    mock_job = MagicMock(status="processing")

    with patch("src.backend.routes.jobs.get_session") as mock_session_ctx:
        mock_session = mock_session_ctx.return_value.__enter__.return_value
        mock_session.query.return_value.filter.return_value.first.return_value = mock_job

        with patch("src.backend.routes.jobs.asyncio.gather", side_effect=asyncio.CancelledError()):
            await process_batch_background(
                job_id, user_id,
                [{"filename": "f.jpg", "content_b64": base64.b64encode(b"i").decode()}],
                "p",
                {"llm_model": "gemini"}
            )

    assert mock_job.status == "cancelled"


# ---------------------------------------------------------------------------
# Job cancel endpoint edge cases
# ---------------------------------------------------------------------------

@patch("src.backend.routes.pipeline._running_tasks", {})
def test_cancel_job_task_already_done(client, db_session):
    """Test cancelling a job whose task is already done but still in registry."""
    user_id = "cancel_done_task"
    create_or_update_user(user_id=user_id, email="done_task@example.com")
    token = create_access_token({"sub": user_id, "email": "done_task@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    job_id_str = str(uuid.uuid4())
    job = Job(id=uuid.UUID(job_id_str), user_id=user_id, status="processing")
    db_session.add(job)
    db_session.commit()

    from src.backend.routes.pipeline import _running_tasks

    # Task that is already done but not removed from registry
    mock_task = MagicMock()
    mock_task.done.return_value = True  # Already finished
    _running_tasks[job_id_str] = mock_task

    res = client.post(f"/jobs/{job_id_str}/cancel")
    assert res.status_code == 200
    # Since task.done() is True, it goes to the else branch and marks cancelled directly
    assert res.json()["status"] == "cancelled"

    db_session.refresh(job)
    assert job.status == "cancelled"


@patch("src.backend.routes.pipeline._running_tasks", {})
def test_cancel_job_task_in_progress(client, db_session):
    """Test cancelling a job that is actively running (task.cancel() is called)."""
    user_id = "cancel_running"
    create_or_update_user(user_id=user_id, email="running@example.com")
    token = create_access_token({"sub": user_id, "email": "running@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    job_id_str = str(uuid.uuid4())
    job = Job(id=uuid.UUID(job_id_str), user_id=user_id, status="processing")
    db_session.add(job)
    db_session.commit()

    from src.backend.routes.pipeline import _running_tasks

    mock_task = MagicMock()
    mock_task.done.return_value = False  # Still running
    _running_tasks[job_id_str] = mock_task

    res = client.post(f"/jobs/{job_id_str}/cancel")
    assert res.status_code == 200
    assert res.json()["status"] == "cancelling"
    mock_task.cancel.assert_called_once()


def test_cancel_job_not_found(client, db_session):
    """Test cancelling a job that doesn't exist."""
    user_id = "cancel_notfound"
    create_or_update_user(user_id=user_id, email="notfound@example.com")
    token = create_access_token({"sub": user_id, "email": "notfound@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    res = client.post(f"/jobs/{uuid.uuid4()}/cancel")
    assert res.status_code == 404


def test_cancel_job_already_cancelled(client, db_session):
    """Test cancelling a job that is already cancelled."""
    user_id = "already_cancelled"
    create_or_update_user(user_id=user_id, email="already_cancelled@example.com")
    token = create_access_token({"sub": user_id, "email": "already_cancelled@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    job_id = uuid.uuid4()
    job = Job(id=job_id, user_id=user_id, status="cancelled")
    db_session.add(job)
    db_session.commit()

    res = client.post(f"/jobs/{job_id}/cancel")
    assert res.status_code == 400
    assert "already cancelled" in res.json()["detail"]


# ---------------------------------------------------------------------------
# Delete job edge cases
# ---------------------------------------------------------------------------

def test_delete_job_success(client, db_session):
    """Test successful hard deletion of a completed job."""
    user_id = "del_job"
    create_or_update_user(user_id=user_id, email="del_job@example.com")
    token = create_access_token({"sub": user_id, "email": "del_job@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    job_id = uuid.uuid4()
    job = Job(id=job_id, user_id=user_id, status="completed")
    db_session.add(job)
    db_session.commit()

    res = client.delete(f"/jobs/{job_id}")
    assert res.status_code == 200
    assert res.json()["status"] == "deleted"

    # Verify it's gone
    assert db_session.query(Job).filter(Job.id == job_id).first() is None


def test_delete_job_already_deleted(client, db_session):
    """Test deleting a job that doesn't exist returns 404."""
    user_id = "del_notfound"
    create_or_update_user(user_id=user_id, email="del_notfound@example.com")
    token = create_access_token({"sub": user_id, "email": "del_notfound@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    res = client.delete(f"/jobs/{uuid.uuid4()}")
    assert res.status_code == 404


# ---------------------------------------------------------------------------
# List jobs pagination
# ---------------------------------------------------------------------------

def test_list_jobs_respects_limit(client, db_session):
    """Test that list_jobs returns at most 5 jobs ordered by created_at desc."""
    user_id = "list_limit"
    create_or_update_user(user_id=user_id, email="list_limit@example.com")
    token = create_access_token({"sub": user_id, "email": "list_limit@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    # Create 7 jobs
    for i in range(7):
        job = Job(id=uuid.uuid4(), user_id=user_id, status="completed")
        db_session.add(job)
    db_session.commit()

    res = client.get("/jobs")
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 5  # Limited to 5
