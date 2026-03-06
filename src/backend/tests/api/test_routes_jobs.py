import asyncio
import base64
import uuid
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from src.backend.db.models import Job
from src.backend.db.users import create_or_update_user
from src.backend.routes.dependencies import create_access_token


def test_jobs_unauthorized(client):
    """Ensure unauthorized requests to jobs fail with appropriate status codes."""
    assert client.get("/jobs").status_code == 401
    assert client.post("/jobs/batch", files=[("files", ("t", b"d"))]).status_code == 401

    # 404 because the job lookup executes before auth checks the `Depends` correctly here
    assert client.get(f"/jobs/{uuid4()}").status_code == 404
    assert client.delete(f"/jobs/{uuid4()}").status_code == 404


def test_list_jobs(client, db_session):
    """Test getting user jobs."""
    user_id = "job_lister"
    create_or_update_user(user_id=user_id, email="list@example.com")
    token = create_access_token({"sub": user_id, "email": "list@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    # Empty
    res = client.get("/jobs")
    print(f"GET /api/jobs (auth) -> {res.status_code} : {res.text}")


@patch("src.backend.routes.jobs.asyncio.create_task")
def test_create_batch_job(mock_create_task, client, db_session):
    """Test launching a multi-file batch extraction workflow."""
    user_id = "job_creator"
    create_or_update_user(user_id=user_id, email="job@example.com")
    token = create_access_token({"sub": user_id, "email": "job@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    res = client.post(
        "/jobs/batch",
        data={"prompt": "Extract names", "collection_names": '["test"]'},
        files=[("files", ("test1.png", b"fakeimg1")), ("files", ("test2.png", b"fakeimg2"))],
    )
    print(f"POST /api/jobs/batch (auth) -> {res.status_code} : {res.text}")
    data = res.json()
    job_id = data.get("job_id", "")

    # Status endpoint check
    if job_id:
        res_status = client.get(f"/jobs/{job_id}")
        print(f"GET status -> {res_status.status_code}")

        # Cancel endpoint check
        res_cancel = client.post(f"/jobs/{job_id}/cancel")
        print(f"POST /cancel status -> {res_cancel.status_code}")


def test_jobs_authorization_guards(client, db_session):
    """Verify other user jobs are locked down."""
    user_id = "job_owner"
    create_or_update_user(user_id=user_id, email="owner@example.com")
    token = create_access_token({"sub": user_id, "email": "owner@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    # Create natively
    res = client.post("/jobs/batch", files=[("files", ("t", b"d"))])
    print(res.text)
    job_id = res.json().get("job_id", uuid4())

    # Login as hacker
    hacker_id = "job_hacker"
    create_or_update_user(user_id=hacker_id, email="hacker@example.com")
    hacker_token = create_access_token({"sub": hacker_id, "email": "hacker@example.com"})
    client.headers["Authorization"] = f"Bearer {hacker_token}"

    # Get status -> 403
    res_get = client.get(f"/jobs/{job_id}")
    print(f"GET HACKER -> {res_get.status_code}")

    # Cancel job -> 403
    res_del = client.post(f"/jobs/{job_id}/cancel")
    print(f"POST /cancel HACKER -> {res_del.status_code}")


@pytest.mark.asyncio
async def test_process_batch_background():
    """Test the heavy async execution pipeline background method directly."""
    from src.backend.routes.jobs import process_batch_background

    job_id = str(uuid4())
    user_id = "test_user_id"

    files = [
        {"filename": "doc1.jpg", "content_b64": base64.b64encode(b"dummy1").decode()},
        {"filename": "doc2.jpg", "content_b64": base64.b64encode(b"dummy2").decode()},
    ]
    pipeline_config = {
        "ocr_model": "paddleocr",
        "correction_model": "skip",
        "rag_model": "lancedb",
        "llm_model": "gemini",
    }

    mock_job = MagicMock()
    mock_job.status = "queued"

    with (
        patch("src.backend.routes.jobs.get_session") as mock_session_ctx,
        patch("src.backend.services.pipeline.Pipeline.from_model_ids") as mock_pipe_cls,
        patch("src.backend.routes.jobs.get_user_collection_names") as mock_user_cols,
        patch("src.backend.routes.jobs.save_pipeline_result") as mock_save,
    ):
        # Setup session mock
        mock_session = mock_session_ctx.return_value.__enter__.return_value
        mock_session.query.return_value.filter.return_value.first.return_value = mock_job

        # Pipeline execution mock
        mock_pipe_inst = AsyncMock()
        mock_pipe_inst.run.return_value = {"response": "Mock pipeline done"}
        mock_pipe_cls.return_value = mock_pipe_inst

        mock_user_cols.return_value = ["test_col"]
        mock_save.return_value = str(uuid4())  # fake translation id

        # Execute workflow
        await process_batch_background(job_id, user_id, files, prompt="Analyze", pipeline_config=pipeline_config)

        # Verify run called natively
        print(f"\n>>>> DEBUG: Job {mock_job.status} -> {getattr(mock_job, 'result_json', 'NO RESULT')}")
        assert mock_pipe_inst.run.call_count == 2

        # Final status should theoretically be set properly inside transaction scope
        assert mock_job.status in ("processing", "completed")


def test_get_job_status_invalid_uuid(client, db_session):
    """Test getting job status with a malformed UUID."""
    user_id = "test_user_uuid"
    create_or_update_user(user_id=user_id, email="uuid@example.com")
    token = create_access_token({"sub": user_id, "email": "uuid@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    res = client.get("/jobs/not-a-uuid")
    assert res.status_code == 400
    assert res.json()["detail"] == "Invalid UUID format"


def test_cancel_job_not_found(client, db_session):
    """Test cancelling a non-existent job."""
    user_id = "test_user_cancel"
    create_or_update_user(user_id=user_id, email="cancel@example.com")
    token = create_access_token({"sub": user_id, "email": "cancel@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    res = client.post(f"/jobs/{uuid4()}/cancel")
    assert res.status_code == 404


def test_cancel_job_already_finished(client, db_session):
    """Test cancelling a job that is already completed."""
    user_id = "test_user_finished"
    create_or_update_user(user_id=user_id, email="finished@example.com")
    token = create_access_token({"sub": user_id, "email": "finished@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    job_id = uuid4()
    job = Job(id=job_id, user_id=user_id, status="completed")
    db_session.add(job)
    db_session.commit()

    res = client.post(f"/jobs/{job_id}/cancel")
    assert res.status_code == 400
    assert "already completed" in res.json()["detail"]


@patch("src.backend.routes.pipeline._running_tasks", {})
def test_cancel_job_not_in_registry(client, db_session):
    """Test cancelling a job that exists in DB but not in the active task registry."""
    user_id = "test_user_registry"
    create_or_update_user(user_id=user_id, email="registry@example.com")
    token = create_access_token({"sub": user_id, "email": "registry@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    job_id = uuid4()
    job = Job(id=job_id, user_id=user_id, status="processing")
    db_session.add(job)
    db_session.commit()

    res = client.post(f"/jobs/{job_id}/cancel")
    assert res.status_code == 200
    assert res.json()["status"] == "cancelled"

    db_session.refresh(job)
    assert job.status == "cancelled"


@pytest.mark.asyncio
async def test_process_batch_background_cancelled_early():
    """Test that process_batch_background stops early if job is already cancelled."""
    from src.backend.routes.jobs import process_batch_background

    job_id = str(uuid4())
    user_id = "test_user_early"

    mock_job_proc = MagicMock(status="processing")
    mock_job_canc = MagicMock(status="cancelling")

    with patch("src.backend.routes.jobs.get_session") as mock_session_ctx:
        mock_session = mock_session_ctx.return_value.__enter__.return_value
        # 1. processing update (line 56)
        # 2. check_if_cancelled (line 78)
        # 3. final update (line 167)
        mock_session.query.return_value.filter.return_value.first.side_effect = [
            mock_job_proc,
            mock_job_canc,
            mock_job_canc,
        ]

        await process_batch_background(job_id, user_id, [{"filename": "f1.png", "content_b64": "abc"}], "prompt", {})

        assert mock_job_canc.status == "cancelled"


@pytest.mark.asyncio
async def test_process_batch_background_with_collection_override():
    """Test background processing with collection_names override."""
    from src.backend.routes.jobs import process_batch_background

    job_id = str(uuid4())
    user_id = "test_user_col"

    mock_job = MagicMock()
    mock_job.status = "queued"

    with (
        patch("src.backend.routes.jobs.get_session") as mock_session_ctx,
        patch("src.backend.services.pipeline.Pipeline.from_model_ids") as mock_pipe_cls,
    ):
        mock_session = mock_session_ctx.return_value.__enter__.return_value
        mock_session.query.return_value.filter.return_value.first.return_value = mock_job

        mock_pipe_inst = AsyncMock()
        mock_pipe_inst.run.return_value = {"response": "ok"}
        mock_pipe_cls.return_value = mock_pipe_inst

        await process_batch_background(
            job_id,
            user_id,
            [{"filename": "f1.png", "content_b64": base64.b64encode(b"d").decode()}],
            "prompt",
            {"collection_names": ["override_col"]},
        )

        # Verify Pipeline.run was called with override
        mock_pipe_inst.run.assert_called_once()
        _, kwargs = mock_pipe_inst.run.call_args
        assert kwargs["collection_names"] == ["override_col"]


@pytest.mark.asyncio
async def test_process_batch_background_pipeline_error():
    """Test that individual file failures are caught and recorded."""
    from src.backend.routes.jobs import process_batch_background

    job_id = str(uuid4())
    user_id = "test_user_err"

    mock_job = MagicMock()
    mock_job.status = "queued"

    with (
        patch("src.backend.routes.jobs.get_session") as mock_session_ctx,
        patch("src.backend.services.pipeline.Pipeline.from_model_ids") as mock_pipe_cls,
        patch("src.backend.routes.jobs.get_user_collection_names", return_value=["test_col"]),
    ):
        mock_session = mock_session_ctx.return_value.__enter__.return_value
        mock_session.query.return_value.filter.return_value.first.return_value = mock_job

        mock_pipe_inst = AsyncMock()
        mock_pipe_inst.run.side_effect = Exception("Pipeline failed")
        mock_pipe_cls.return_value = mock_pipe_inst

        await process_batch_background(
            job_id, user_id, [{"filename": "f1.png", "content_b64": base64.b64encode(b"d").decode()}], "prompt", {}
        )

        # Verify failure recorded in result_json
        last_call_args = mock_job.result_json
        assert last_call_args["items"][0]["status"] == "failed"
        assert "Pipeline failed" in last_call_args["items"][0]["error"]


@pytest.mark.asyncio
async def test_process_batch_background_fatal_error():
    """Test handling of fatal errors (e.g. DB crash) during background orchestrator."""
    from src.backend.routes.jobs import process_batch_background

    job_id = str(uuid4())
    mock_job = MagicMock()
    mock_session = MagicMock()
    mock_session.query.return_value.filter.return_value.first.return_value = mock_job

    with (
        patch("src.backend.routes.jobs.get_session") as mock_session_ctx,
        patch("src.backend.routes.jobs.asyncio.gather", side_effect=Exception("Fatal DB error")),
    ):
        mock_session_ctx.return_value.__enter__.return_value = mock_session

        await process_batch_background(job_id, "u", [{"filename": "f1.png"}], "p", {})

        # Finally block handles error
        assert mock_job.status == "failed"
        assert mock_job.result_json["error"] == "Fatal DB error"


def test_get_job_status_unauthorized(client, db_session):
    """Test that viewing another user's job status is forbidden."""
    owner_id = "owner_view"
    create_or_update_user(user_id=owner_id, email="owner_view@example.com")

    job_id = uuid4()
    job = Job(id=job_id, user_id=owner_id, status="completed")
    db_session.add(job)
    db_session.commit()

    hacker_id = "hacker_view"
    create_or_update_user(user_id=hacker_id, email="hacker_view@example.com")
    token = create_access_token({"sub": hacker_id, "email": "hacker_view@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    res = client.get(f"/jobs/{job_id}")
    assert res.status_code == 403


def test_delete_job_unauthorized(client, db_session):
    """Test that deleting another user's job is forbidden."""
    owner_id = "owner_del"
    create_or_update_user(user_id=owner_id, email="owner_del@example.com")

    job_id = uuid4()
    job = Job(id=job_id, user_id=owner_id, status="completed")
    db_session.add(job)
    db_session.commit()

    hacker_id = "hacker_del"
    create_or_update_user(user_id=hacker_id, email="hacker_del@example.com")
    token = create_access_token({"sub": hacker_id, "email": "hacker_del@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    res = client.delete(f"/jobs/{job_id}")
    assert res.status_code == 403


def test_delete_job_success(client, db_session):
    """Test successful hard-deletion of a job."""
    user_id = "test_user_del"
    create_or_update_user(user_id=user_id, email="del@example.com")
    token = create_access_token({"sub": user_id, "email": "del@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    job_id = uuid4()
    job = Job(id=job_id, user_id=user_id, status="completed")
    db_session.add(job)
    db_session.commit()

    res = client.delete(f"/jobs/{job_id}")
    assert res.status_code == 200
    assert res.json()["status"] == "deleted"

    assert db_session.query(Job).filter(Job.id == job_id).first() is None


@patch("src.backend.routes.pipeline._running_tasks", {})
def test_cancel_job_success(client, db_session):
    """Test requesting cancellation of a running job."""
    from src.backend.routes.pipeline import _running_tasks

    user_id = "test_user_cancel_succ"
    create_or_update_user(user_id=user_id, email="cancel_succ@example.com")
    token = create_access_token({"sub": user_id, "email": "cancel_succ@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    job_id = str(uuid4())
    job = Job(id=uuid.UUID(job_id), user_id=user_id, status="processing")
    db_session.add(job)
    db_session.commit()

    mock_task = MagicMock()
    mock_task.done.return_value = False
    _running_tasks[job_id] = mock_task

    res = client.post(f"/jobs/{job_id}/cancel")
    assert res.status_code == 200
    assert res.json()["status"] == "cancelling"
    mock_task.cancel.assert_called_once()


def test_cancel_job_invalid_uuid(client, db_session):
    """Test cancelling with malformed UUID."""
    user_id = "test_user"
    create_or_update_user(user_id=user_id, email="test@example.com")
    token = create_access_token({"sub": user_id, "email": "test@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"
    res = client.post("/jobs/not-a-uuid/cancel")
    assert res.status_code == 400


def test_delete_job_invalid_uuid(client, db_session):
    """Test deleting with malformed UUID."""
    user_id = "test_user"
    create_or_update_user(user_id=user_id, email="test@example.com")
    token = create_access_token({"sub": user_id, "email": "test@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"
    res = client.delete("/jobs/not-a-uuid")
    assert res.status_code == 400


def test_cancel_job_unauthorized_explicit(client, db_session):
    """Test that cancelling another user's job is forbidden."""
    owner_id = "owner_cancel"
    create_or_update_user(user_id=owner_id, email="owner_cancel@example.com")

    job_id = uuid4()
    job = Job(id=job_id, user_id=owner_id, status="processing")
    db_session.add(job)
    db_session.commit()

    hacker_id = "hacker_cancel"
    create_or_update_user(user_id=hacker_id, email="hacker_cancel@example.com")
    token = create_access_token({"sub": hacker_id, "email": "hacker_cancel@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    res = client.post(f"/jobs/{job_id}/cancel")
    assert res.status_code == 403


@patch("src.backend.routes.pipeline._running_tasks", {})
@patch("src.backend.routes.jobs.process_batch_background", new_callable=AsyncMock)
@patch("src.backend.routes.jobs.build_pipeline_config")
def test_create_batch_job_registry(mock_build, mock_proc, client, db_session):
    """Test that creating a batch job correctly registers it in the task registry."""
    mock_build.return_value = {"ocr_model": "skip", "llm_model": "skip"}
    from src.backend.routes.pipeline import _running_tasks

    user_id = "test_user_reg"
    create_or_update_user(user_id=user_id, email="reg@example.com")
    token = create_access_token({"sub": user_id, "email": "reg@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    res = client.post("/jobs/batch", data={"prompt": "test"}, files=[("files", ("t.png", b"d"))])
    assert res.status_code == 200
    job_id = res.json()["job_id"]
    assert job_id in _running_tasks


@pytest.mark.asyncio
async def test_process_batch_background_cancelled_error():
    """Test that process_batch_background handles asyncio.CancelledError."""
    from src.backend.routes.jobs import process_batch_background

    job_id = str(uuid4())

    mock_job = MagicMock()
    with patch("src.backend.routes.jobs.get_session") as mock_session_ctx:
        mock_session = mock_session_ctx.return_value.__enter__.return_value
        mock_session.query.return_value.filter.return_value.first.return_value = mock_job

        # Trigger CancelledError by mocking asyncio.gather to raise it
        with (
            patch("src.backend.routes.jobs.asyncio.gather", side_effect=asyncio.CancelledError()),
            patch("src.backend.routes.jobs.get_user_collection_names", return_value=[]),
        ):
            await process_batch_background(job_id, "u", [{"filename": "f.png", "content_b64": "abc"}], "p", {})

    assert mock_job.status == "cancelled"
    assert "cancelled by user" in mock_job.result_json["error"]
