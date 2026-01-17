import os
from celery import Celery

# Redis configuration from environment or defaults
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = os.getenv("REDIS_PORT", "6379")
REDIS_URL = f"redis://{REDIS_HOST}:{REDIS_PORT}/0"

# Celery application setup
celery_app = Celery(
    "interpres_worker",
    broker=REDIS_URL,
    backend=REDIS_URL
)

# Configuration updates
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    # Ensure tasks are eagerly executed in tests, but async in prod
    task_always_eager=False,
)

# Auto-discover tasks from these modules
celery_app.autodiscover_tasks(["tasks"], force=True)

if __name__ == "__main__":
    celery_app.start()
