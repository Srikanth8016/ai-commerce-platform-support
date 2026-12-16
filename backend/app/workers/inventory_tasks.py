"""Celery background tasks for inventory reservation expiration."""

import asyncio
from typing import Any

from app.core.config import get_settings
from app.core.database import DatabaseManager
from app.core.logging import get_logger
from app.infrastructure.celery_app import celery_app
from app.modules.inventory.services import InventoryService

logger = get_logger(__name__)


async def _run_expiration_batch(batch_size: int) -> int:
    settings = get_settings()
    manager = DatabaseManager()
    manager.init(settings)
    try:
        async with manager.session() as session:
            service = InventoryService(session)
            return await service.expire_reservations(batch_size=batch_size)
    finally:
        await manager.close()


@celery_app.task(  # type: ignore[untyped-decorator]
    name="app.workers.inventory_tasks.expire_stale_reservations",
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def expire_stale_reservations(self: Any, batch_size: int = 100) -> dict[str, int | str]:
    """Expire stale active inventory reservations in bounded, idempotent batches."""
    expired_count = asyncio.run(_run_expiration_batch(batch_size=batch_size))
    task_id = str(getattr(self.request, "id", "unknown"))
    logger.info(
        "inventory_reservations_expired",
        task_id=task_id,
        expired_count=expired_count,
        batch_size=batch_size,
    )
    return {"status": "ok", "expired_count": expired_count, "task_id": task_id}
