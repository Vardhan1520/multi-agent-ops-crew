"""Dispatch a task to whichever execution backend is configured (see TASK_RUNNER)."""
import logging
from concurrent.futures import ThreadPoolExecutor

from .config import settings

logger = logging.getLogger(__name__)
_pool = ThreadPoolExecutor(max_workers=settings.thread_workers, thread_name_prefix="task-runner")


def _safe_run(task_id: int) -> None:
    from .orchestrator import run_task

    try:
        run_task(task_id)
    except Exception:  # noqa: BLE001
        logger.exception("Unhandled error while running task %s", task_id)


def submit_task(task_id: int) -> None:
    mode = settings.task_runner
    if mode == "celery":
        from .worker import run_task_job

        run_task_job.delay(task_id)
    elif mode == "inline":
        _safe_run(task_id)
    else:
        _pool.submit(_safe_run, task_id)
