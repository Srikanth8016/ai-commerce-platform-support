"""Unit tests for Pydantic Settings configuration validation and secret safety."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.logging import redact_sensitive_fields


def test_settings_loads_valid_configuration(test_settings: Settings) -> None:
    """Verify typed sub-configs and valid settings attributes."""
    assert test_settings.APP_ENV == "testing"
    assert test_settings.API_V1_PREFIX == "/api/v1"
    assert test_settings.CORS_ORIGINS == ["http://localhost:5173"]
    assert test_settings.database.pool_size == 10
    assert test_settings.redis.socket_timeout == 5.0
    assert test_settings.celery.task_time_limit == 300
    assert test_settings.groq.default_model == "llama-3.3-70b-versatile"


def test_settings_parses_comma_separated_cors_origins() -> None:
    """Verify comma-separated CORS_ORIGINS string parses into a list."""
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        CORS_ORIGINS="http://localhost:5173, http://localhost:5174 ",  # type: ignore[arg-type]
        DATABASE_URL="postgresql+asyncpg://u:p@localhost:5432/db",
        REDIS_URL="redis://localhost:6379/0",
        CELERY_BROKER_URL="redis://localhost:6379/1",
        CELERY_RESULT_BACKEND="redis://localhost:6379/2",
    )
    assert settings.CORS_ORIGINS == ["http://localhost:5173", "http://localhost:5174"]


def test_settings_requires_database_and_redis_urls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify missing required connection URLs raise ValidationError."""
    for key in (
        "DATABASE_URL",
        "REDIS_URL",
        "CELERY_BROKER_URL",
        "CELERY_RESULT_BACKEND",
    ):
        monkeypatch.delenv(key, raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # type: ignore[call-arg]


def test_settings_rejects_non_asyncpg_database_url() -> None:
    """Verify sync postgresql:// URL is rejected in favor of postgresql+asyncpg://."""
    with pytest.raises(ValidationError, match="postgresql\\+asyncpg://"):
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            DATABASE_URL="postgresql://u:p@localhost:5432/db",
            REDIS_URL="redis://localhost:6379/0",
            CELERY_BROKER_URL="redis://localhost:6379/1",
            CELERY_RESULT_BACKEND="redis://localhost:6379/2",
        )


def test_settings_enforces_production_guardrails() -> None:
    """Verify production mode rejects debug mode and placeholder secrets."""
    with pytest.raises(ValidationError, match="APP_DEBUG"):
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            APP_ENV="production",
            APP_DEBUG=True,
            SECRET_KEY="a-very-real-looking-non-placeholder-key",
            DATABASE_URL="postgresql+asyncpg://u:realpass@db.internal:5432/prod",
            REDIS_URL="redis://redis.internal:6379/0",
            CELERY_BROKER_URL="redis://redis.internal:6379/1",
            CELERY_RESULT_BACKEND="redis://redis.internal:6379/2",
        )

    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            APP_ENV="production",
            APP_DEBUG=False,
            SECRET_KEY="replace-with-a-secure-random-secret-key",
            DATABASE_URL="postgresql+asyncpg://u:realpass@db.internal:5432/prod",
            REDIS_URL="redis://redis.internal:6379/0",
            CELERY_BROKER_URL="redis://redis.internal:6379/1",
            CELERY_RESULT_BACKEND="redis://redis.internal:6379/2",
        )


def test_logging_redacts_sensitive_fields() -> None:
    """Verify structlog secret redaction masks credentials recursively."""
    event = {
        "event": "config_loaded",
        "groq_api_key": "gsk_super_secret",
        "nested": {"password": "my-password", "safe": "ok"},
    }
    redacted = redact_sensitive_fields(None, "info", event)
    assert redacted["groq_api_key"] == "[REDACTED]"
    assert redacted["nested"]["password"] == "[REDACTED]"
    assert redacted["nested"]["safe"] == "ok"
