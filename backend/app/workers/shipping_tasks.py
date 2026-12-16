"""Celery background tasks for tracking sync, reconciliation, and stale shipment checks."""

import asyncio
from typing import Any

from app.core.config import get_settings
from app.core.database import DatabaseManager
from app.core.logging import get_logger
from app.infrastructure.celery_app import celery_app
from app.modules.shipping.providers import get_shipping_provider
from app.modules.shipping.service import ShippingService

logger = get_logger(__name__)


async def _run_stale_shipment_detection(stale_hours: int, batch_size: int) -> int:
    settings = get_settings()
    manager = DatabaseManager()
    manager.init(settings)
    try:
        async with manager.session() as session:
            provider = get_shipping_provider(settings=settings)
            service = ShippingService(session=session, provider=provider)
            return await service.detect_stale_shipments(
                stale_hours=stale_hours,
                batch_size=batch_size,
            )
    finally:
        await manager.close()


@celery_app.task(  # type: ignore[untyped-decorator]
    name="app.workers.shipping_tasks.detect_stale_shipments",
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def detect_stale_shipments(
    self: Any,
    stale_hours: int = 72,
    batch_size: int = 100,
) -> dict[str, int | str]:
    """Detect active shipments without tracking updates beyond stale_hours."""
    stale_count = asyncio.run(
        _run_stale_shipment_detection(stale_hours=stale_hours, batch_size=batch_size)
    )
    task_id = str(getattr(self.request, "id", "unknown"))
    logger.info(
        "shipping.stale_check_completed",
        task_id=task_id,
        stale_count=stale_count,
        stale_hours=stale_hours,
    )
    return {"status": "ok", "stale_count": stale_count, "task_id": task_id}


@celery_app.task(  # type: ignore[untyped-decorator]
    name="app.workers.shipping_tasks.sync_shipment_tracking",
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def sync_shipment_tracking(self: Any, batch_size: int = 100) -> dict[str, int | str]:
    """Idempotent placeholder for scheduled carrier tracking synchronization."""
    task_id = str(getattr(self.request, "id", "unknown"))
    logger.info(
        "shipping.tracking_sync_placeholder",
        task_id=task_id,
        batch_size=batch_size,
    )
    return {"status": "ok", "synced_count": 0, "task_id": task_id}


@celery_app.task(  # type: ignore[untyped-decorator]
    name="app.workers.shipping_tasks.reconcile_shipment_statuses",
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def reconcile_shipment_statuses(self: Any, batch_size: int = 100) -> dict[str, int | str]:
    """Idempotent placeholder for periodic shipment-to-order fulfillment reconciliation."""
    task_id = str(getattr(self.request, "id", "unknown"))
    logger.info(
        "shipping.reconciliation_placeholder",
        task_id=task_id,
        batch_size=batch_size,
    )
    return {"status": "ok", "checked_count": 0, "task_id": task_id}
