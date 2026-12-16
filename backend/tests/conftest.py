"""Shared pytest configuration and test fixtures without real credentials."""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

# Ensure module-level imports (e.g., app.main, app.infrastructure.celery_app)
# never require a local .env file or real credentials during unit test collection,
# while preserving real .env values when present for integration tests.
_ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"
if not _ROOT_ENV.exists():
    os.environ.setdefault("APP_ENV", "testing")
    os.environ.setdefault(
        "DATABASE_URL",
        "postgresql+asyncpg://test_user:test_pass@localhost:5432/test_db",
    )
    os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
    os.environ.setdefault("CELERY_BROKER_URL", "redis://localhost:6379/1")
    os.environ.setdefault("CELERY_RESULT_BACKEND", "redis://localhost:6379/2")
    os.environ.setdefault("SECRET_KEY", "test-only-jwt-signing-secret-key-not-for-prod")

from app.core.config import Settings, get_settings  # noqa: E402


@pytest.fixture
def test_settings() -> Settings:
    """Return isolated test Settings without reading any local .env file."""
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        APP_ENV="testing",
        APP_DEBUG=True,
        SECRET_KEY="test-only-jwt-signing-secret-key-not-for-prod",
        CORS_ORIGINS=["http://localhost:5173"],
        DATABASE_URL="postgresql+asyncpg://test_user:test_pass@localhost:5432/test_db",
        REDIS_URL="redis://localhost:6379/0",
        CELERY_BROKER_URL="redis://localhost:6379/1",
        CELERY_RESULT_BACKEND="redis://localhost:6379/2",
        CELERY_TASK_ALWAYS_EAGER=True,
        LOG_LEVEL="INFO",
        LOG_FORMAT="json",
    )


@pytest.fixture(autouse=True)
def clear_settings_cache() -> Iterator[None]:
    """Ensure lru_cache on get_settings does not leak across tests."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
