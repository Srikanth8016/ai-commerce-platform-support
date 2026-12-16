"""Celery application configuration isolated from the FastAPI web runtime."""

from celery import Celery

from app.core.config import Settings, get_settings
from app.core.logging import configure_logging


def create_celery_app(settings: Settings | None = None) -> Celery:
    """Create and configure the Celery application using Redis broker/backend."""
    cfg = settings or get_settings()
    configure_logging(log_level=cfg.LOG_LEVEL, log_format=cfg.LOG_FORMAT)

    celery_cfg = cfg.celery
    app = Celery(
        "ai_commerce_worker",
        broker=celery_cfg.broker_url.get_secret_value(),
        backend=celery_cfg.result_backend.get_secret_value(),
        include=[
            "app.workers.system_tasks",
            "app.workers.inventory_tasks",
            "app.workers.cart_tasks",
            "app.workers.order_tasks",
            "app.workers.shipping_tasks",
            "app.workers.returns_refunds_tasks",
        ],
    )

    app.conf.update(
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
        task_track_started=True,
        task_soft_time_limit=celery_cfg.task_soft_time_limit,
        task_time_limit=celery_cfg.task_time_limit,
        task_always_eager=celery_cfg.task_always_eager,
        task_acks_late=True,
        task_reject_on_worker_lost=True,
        broker_connection_retry_on_startup=True,
        result_expires=3600,
        worker_prefetch_multiplier=1,
    )
    return app


celery_app = create_celery_app()
