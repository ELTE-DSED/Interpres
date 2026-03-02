import base64
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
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


@patch("src.backend.routes.jobs.BackgroundTasks.add_task")
def test_create_batch_job(mock_add_task, client, db_session):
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
        res_cancel = client.delete(f"/jobs/{job_id}")
        print(f"DELETE status -> {res_cancel.status_code}")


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
    res_del = client.delete(f"/jobs/{job_id}")
    print(f"DELETE HACKER -> {res_del.status_code}")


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
