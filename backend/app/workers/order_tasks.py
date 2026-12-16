"""Celery background tasks for pending order expiration and notification placeholders."""

import asyncio
from typing import Any

from app.core.config import get_settings
from app.core.database import DatabaseManager
from app.core.logging import get_logger
from app.infrastructure.celery_app import celery_app
from app.modules.orders.service import DEFAULT_PENDING_ORDER_EXPIRATION_HOURS, OrderService

logger = get_logger(__name__)


async def _run_pending_order_expiration(older_than_hours: int, batch_size: int) -> int:
    settings = get_settings()
    manager = DatabaseManager()
    manager.init(settings)
    try:
        async with manager.session() as session:
            service = OrderService(session)
            return await service.expire_pending_orders(
                older_than_hours=older_than_hours,
                batch_size=batch_size,
            )
    finally:
        await manager.close()


@celery_app.task(  # type: ignore[untyped-decorator]
    name="app.workers.order_tasks.expire_stale_pending_orders",
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def expire_stale_pending_orders(
    self: Any,
    older_than_hours: int = DEFAULT_PENDING_ORDER_EXPIRATION_HOURS,
    batch_size: int = 100,
) -> dict[str, int | str]:
    """Expire stale pending orders in bounded, idempotent batches."""
    expired_count = asyncio.run(
        _run_pending_order_expiration(
            older_than_hours=older_than_hours,
            batch_size=batch_size,
        )
    )
    task_id = str(getattr(self.request, "id", "unknown"))
    logger.info(
        "orders_expired",
        task_id=task_id,
        expired_count=expired_count,
        older_than_hours=older_than_hours,
        batch_size=batch_size,
    )
    return {"status": "ok", "expired_count": expired_count, "task_id": task_id}


@celery_app.task(  # type: ignore[untyped-decorator]
    name="app.workers.order_tasks.send_order_confirmation_notification",
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def send_order_confirmation_notification(
    self: Any,
    order_id: str,
    order_number: str,
    user_id: str,
) -> dict[str, str]:
    """Idempotent placeholder for sending order confirmation notifications."""
    task_id = str(getattr(self.request, "id", "unknown"))
    logger.info(
        "order_confirmation_notification_queued",
        task_id=task_id,
        order_id=order_id,
        order_number=order_number,
        user_id=user_id,
    )
    return {
        "status": "queued",
        "event": "order_confirmation",
        "order_id": order_id,
        "order_number": order_number,
        "task_id": task_id,
    }


@celery_app.task(  # type: ignore[untyped-decorator]
    name="app.workers.order_tasks.send_order_status_notification",
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def send_order_status_notification(
    self: Any,
    order_id: str,
    order_number: str,
    new_status: str,
) -> dict[str, str]:
    """Idempotent placeholder for sending order status update notifications."""
    task_id = str(getattr(self.request, "id", "unknown"))
    logger.info(
        "order_status_notification_queued",
        task_id=task_id,
        order_id=order_id,
        order_number=order_number,
        new_status=new_status,
    )
    return {
        "status": "queued",
        "event": "order_status_changed",
        "order_id": order_id,
        "order_number": order_number,
        "new_status": new_status,
        "task_id": task_id,
    }
