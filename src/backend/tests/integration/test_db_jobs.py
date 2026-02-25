import uuid
from src.backend.db.jobs import create_job, get_job, get_user_jobs, update_job_status
from src.backend.db.users import create_or_update_user

def test_job_crud_lifecycle(db_session):
    """Test full pipeline job instantiation, querying, and updating within the SQLite database."""
    user_id = "job_test_user_id"
    create_or_update_user(user_id=user_id, email="job_user@example.com")
    
    # 1. Create a job
    job = create_job(db=db_session, user_id=user_id)
    assert job.id is not None
    assert job.status == "queued"
    assert job.user_id == user_id
    
    # 2. Get job by ID
    fetched_job = get_job(db=db_session, job_id=job.id)
    assert fetched_job is not None
    assert fetched_job.id == job.id
    
    # 3. Get jobs by user
    user_jobs = get_user_jobs(db=db_session, user_id=user_id)
    assert len(user_jobs) == 1
    assert user_jobs[0].id == job.id
    
    # 4. Update job status
    result_data = {"processed_pages": 4, "accuracy": 99.5}
    updated_job = update_job_status(db=db_session, job_id=job.id, status="completed", result_json=result_data)
    assert updated_job is not None
    assert updated_job.status == "completed"
    assert updated_job.result_json == result_data
    
    # 4b. Status only update
    updated_job2 = update_job_status(db=db_session, job_id=job.id, status="archived")
    assert updated_job2.status == "archived"
    assert updated_job2.result_json == result_data # Not overwritten when none
    
    # 5. Non-existent job
    fake_id = uuid.uuid4()
    assert update_job_status(db=db_session, job_id=fake_id, status="failed") is None
    assert get_job(db=db_session, job_id=fake_id) is None
