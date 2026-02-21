import uuid

from sqlalchemy.orm import Session

from .models import Job


def create_job(db: Session, user_id: str | None = None) -> Job:
    """Create a new job in queued state."""
    job = Job(user_id=user_id, status="queued")
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def get_job(db: Session, job_id: uuid.UUID) -> Job | None:
    """Retrieve a job by its ID."""
    return db.query(Job).filter(Job.id == job_id).first()


def get_user_jobs(db: Session, user_id: str, limit: int = 50, skip: int = 0) -> list[Job]:
    """Retrieve jobs for a specific user, ordered by newest first."""
    return db.query(Job).filter(Job.user_id == user_id).order_by(Job.created_at.desc()).offset(skip).limit(limit).all()


def update_job_status(db: Session, job_id: uuid.UUID, status: str, result_json: dict | None = None) -> Job | None:
    """Update job status and optionally store result details."""
    job = get_job(db, job_id)
    if job:
        job.status = status
        if result_json is not None:
            job.result_json = result_json
        db.commit()
        db.refresh(job)
    return job
