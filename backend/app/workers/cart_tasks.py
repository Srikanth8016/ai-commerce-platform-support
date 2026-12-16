"""Celery background tasks for expiring stale active shopping carts."""

import asyncio
from typing import Any

from app.core.config import get_settings
from app.core.database import DatabaseManager
from app.core.logging import get_logger
from app.infrastructure.celery_app import celery_app
from app.modules.cart.service import CartService

logger = get_logger(__name__)


async def _run_cart_expiration_batch(batch_size: int) -> int:
    settings = get_settings()
    manager = DatabaseManager()
    manager.init(settings)
    try:
        async with manager.session() as session:
            service = CartService(session)
            return await service.expire_stale_carts(batch_size=batch_size)
    finally:
        await manager.close()


@celery_app.task(  # type: ignore[untyped-decorator]
    name="app.workers.cart_tasks.expire_stale_carts",
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def expire_stale_carts(self: Any, batch_size: int = 100) -> dict[str, int | str]:
    """Expire stale active customer/guest carts in bounded, idempotent batches."""
    expired_count = asyncio.run(_run_cart_expiration_batch(batch_size=batch_size))
    task_id = str(getattr(self.request, "id", "unknown"))
    logger.info(
        "carts_expired",
        task_id=task_id,
        expired_count=expired_count,
        batch_size=batch_size,
    )
    return {"status": "ok", "expired_count": expired_count, "task_id": task_id}
