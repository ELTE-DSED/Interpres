from celery_config import celery_app
from tasks import process_batch_task  # Import to register task

if __name__ == "__main__":
    # Start worker with: celery -A worker.celery_app worker --loglevel=info
    pass
