"""Celery background tasks for refund reconciliation, return expiry, and notifications."""

import asyncio
from typing import Any

from app.core.config import get_settings
from app.core.database import DatabaseManager
from app.core.logging import get_logger
from app.infrastructure.celery_app import celery_app
from app.modules.payments.providers import get_payment_provider
from app.modules.refunds.service import RefundService
from app.modules.returns.service import ReturnService

logger = get_logger(__name__)


async def _run_refund_reconciliation(stale_minutes: int, batch_size: int) -> int:
    settings = get_settings()
    manager = DatabaseManager()
    manager.init(settings)
    try:
        async with manager.session() as session:
            provider = get_payment_provider(settings=settings)
            service = RefundService(session=session, provider=provider)
            return await service.reconcile_stuck_refunds(
                stale_minutes=stale_minutes,
                batch_size=batch_size,
            )
    finally:
        await manager.close()


async def _run_return_expiration(stale_days: int, batch_size: int) -> int:
    settings = get_settings()
    manager = DatabaseManager()
    manager.init(settings)
    try:
        async with manager.session() as session:
            service = ReturnService(session=session)
            return await service.expire_stale_returns(
                stale_days=stale_days,
                batch_size=batch_size,
            )
    finally:
        await manager.close()


@celery_app.task(  # type: ignore[untyped-decorator]
    name="app.workers.returns_refunds_tasks.reconcile_stuck_refunds",
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def reconcile_stuck_refunds(
    self: Any,
    stale_minutes: int = 30,
    batch_size: int = 100,
) -> dict[str, int | str]:
    """Reconcile pending/processing refunds with the configured payment provider."""
    reconciled_count = asyncio.run(
        _run_refund_reconciliation(stale_minutes=stale_minutes, batch_size=batch_size)
    )
    task_id = str(getattr(self.request, "id", "unknown"))
    logger.info(
        "refunds.reconciliation_completed",
        task_id=task_id,
        reconciled_count=reconciled_count,
    )
    return {"status": "ok", "reconciled_count": reconciled_count, "task_id": task_id}


@celery_app.task(  # type: ignore[untyped-decorator]
    name="app.workers.returns_refunds_tasks.expire_stale_returns",
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def expire_stale_returns(
    self: Any,
    stale_days: int = 14,
    batch_size: int = 100,
) -> dict[str, int | str]:
    """Cancel stale requested/approved return requests beyond stale_days."""
    expired_count = asyncio.run(
        _run_return_expiration(stale_days=stale_days, batch_size=batch_size)
    )
    task_id = str(getattr(self.request, "id", "unknown"))
    logger.info("returns.expired_stale", task_id=task_id, expired_count=expired_count)
    return {"status": "ok", "expired_count": expired_count, "task_id": task_id}


@celery_app.task(  # type: ignore[untyped-decorator]
    name="app.workers.returns_refunds_tasks.notify_pending_return_processing",
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def notify_pending_return_processing(
    self: Any,
    return_id: str,
    return_number: str,
) -> dict[str, str]:
    """Idempotent notification placeholder for return processing updates."""
    task_id = str(getattr(self.request, "id", "unknown"))
    logger.info(
        "returns.notification_placeholder",
        task_id=task_id,
        return_id=return_id,
        return_number=return_number,
    )
    return {
        "status": "queued",
        "return_id": return_id,
        "return_number": return_number,
        "task_id": task_id,
    }
