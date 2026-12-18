"""Celery worker.  Start with:  celery -A app.worker.celery_app worker --loglevel=info --concurrency=4"""
from celery import Celery

from .config import settings

celery_app = Celery("ops_crew", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_acks_late=True,
    worker_prefetch_multiplier=1,  # long-running tasks: don't hoard jobs
)


@celery_app.task(name="ops_crew.run_task")
def run_task_job(task_id: int) -> None:
    from .orchestrator import run_task

    run_task(task_id)
