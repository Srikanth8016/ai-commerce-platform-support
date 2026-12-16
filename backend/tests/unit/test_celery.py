"""Unit tests for Celery application configuration and worker task registration."""

from app.core.config import Settings
from app.infrastructure.celery_app import create_celery_app
from app.workers.system_tasks import ping_worker


def test_celery_app_configuration(test_settings: Settings) -> None:
    """Verify Celery uses Redis broker/backend, JSON serialization, and time limits."""
    celery_instance = create_celery_app(settings=test_settings)

    assert celery_instance.conf.broker_url == test_settings.CELERY_BROKER_URL.get_secret_value()
    assert (
        celery_instance.conf.result_backend
        == test_settings.CELERY_RESULT_BACKEND.get_secret_value()
    )
    assert celery_instance.conf.task_serializer == "json"
    assert celery_instance.conf.result_serializer == "json"
    assert celery_instance.conf.accept_content == ["json"]
    assert celery_instance.conf.task_track_started is True
    assert celery_instance.conf.task_soft_time_limit == test_settings.CELERY_TASK_SOFT_TIME_LIMIT
    assert celery_instance.conf.task_time_limit == test_settings.CELERY_TASK_TIME_LIMIT
    assert celery_instance.conf.task_acks_late is True
    assert "app.workers.system_tasks" in celery_instance.conf.include


def test_ping_worker_task_registered_and_executes() -> None:
    """Verify ping_worker task is registered and returns expected status."""
    assert ping_worker.name == "app.workers.system_tasks.ping_worker"
    result = ping_worker.apply().get()
    assert result["status"] == "ok"
    assert result["worker"] == "celery"
    assert "task_id" in result
