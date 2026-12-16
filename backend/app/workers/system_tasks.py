"""Minimal system Celery tasks for worker registration verification."""

from typing import Any

from app.core.logging import get_logger
from app.infrastructure.celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(  # type: ignore[untyped-decorator]
    name="app.workers.system_tasks.ping_worker",
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def ping_worker(self: Any) -> dict[str, str]:
    """Verify Celery worker registration and task execution."""
    task_id = str(getattr(self.request, "id", "unknown"))
    logger.info("celery_ping_worker_executed", task_id=task_id)
    return {"status": "ok", "worker": "celery", "task_id": task_id}
