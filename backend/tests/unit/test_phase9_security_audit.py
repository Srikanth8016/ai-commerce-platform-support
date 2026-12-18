"""Phase 9.1 Security, Configuration Hardening & Middleware Audit Tests."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from app.core.config import Settings
from app.main import create_app
from app.modules.auth.security import (
    hash_password,
    validate_password_strength,
    verify_password,
)


def test_production_settings_reject_weak_secret_and_wildcard_cors() -> None:
    with pytest.raises(ValueError, match="32 characters"):
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            APP_ENV="production",
            APP_DEBUG=False,
            SECRET_KEY=SecretStr("short-secret"),
            DATABASE_URL=SecretStr("postgresql+asyncpg://u:p@db.internal:5432/prod"),
            REDIS_URL=SecretStr("redis://localhost:6379/0"),
            CELERY_BROKER_URL=SecretStr("redis://localhost:6379/1"),
            CELERY_RESULT_BACKEND=SecretStr("redis://localhost:6379/2"),
            PAYMENT_ENVIRONMENT="live",
            PAYMENT_PROVIDER="stripe",
            PAYMENT_API_KEY=SecretStr("sk_live_valid_key_123456"),
            PAYMENT_WEBHOOK_SECRET=SecretStr("whsec_valid_secret_123456"),
            PAYMENT_BASE_URL="https://api.stripe.com",
            SHIPPING_ENVIRONMENT="live",
            SHIPPING_PROVIDER="shippo",
            SHIPPING_API_KEY=SecretStr("shippo_live_valid_123456"),
            SHIPPING_WEBHOOK_SECRET=SecretStr("whsec_ship_valid_123456"),
            SHIPPING_BASE_URL="https://api.goshippo.com",
        )

    with pytest.raises(ValueError, match="Wildcard"):
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            APP_ENV="production",
            APP_DEBUG=False,
            SECRET_KEY=SecretStr("a-very-strong-production-jwt-secret-key-32+"),
            CORS_ORIGINS=["*"],
            DATABASE_URL=SecretStr("postgresql+asyncpg://u:p@db.internal:5432/prod"),
            REDIS_URL=SecretStr("redis://localhost:6379/0"),
            CELERY_BROKER_URL=SecretStr("redis://localhost:6379/1"),
            CELERY_RESULT_BACKEND=SecretStr("redis://localhost:6379/2"),
            PAYMENT_ENVIRONMENT="live",
            PAYMENT_PROVIDER="stripe",
            PAYMENT_API_KEY=SecretStr("sk_live_valid_key_123456"),
            PAYMENT_WEBHOOK_SECRET=SecretStr("whsec_valid_secret_123456"),
            PAYMENT_BASE_URL="https://api.stripe.com",
            SHIPPING_ENVIRONMENT="live",
            SHIPPING_PROVIDER="shippo",
            SHIPPING_API_KEY=SecretStr("shippo_live_valid_123456"),
            SHIPPING_WEBHOOK_SECRET=SecretStr("whsec_ship_valid_123456"),
            SHIPPING_BASE_URL="https://api.goshippo.com",
        )


async def test_security_headers_payload_limit_docs_and_metrics_auth(
    test_settings: Settings,
) -> None:
    hardened = test_settings.model_copy(
        update={
            "APP_ENV": "production",
            "APP_DEBUG": False,
            "SECRET_KEY": SecretStr("a-very-strong-production-jwt-secret-key-32+"),
            "PAYMENT_ENVIRONMENT": "live",
            "PAYMENT_PROVIDER": "stripe",
            "PAYMENT_API_KEY": SecretStr("sk_live_valid_key_123456"),
            "PAYMENT_WEBHOOK_SECRET": SecretStr("whsec_valid_secret_123456"),
            "PAYMENT_BASE_URL": "https://api.stripe.com",
            "SHIPPING_ENVIRONMENT": "live",
            "SHIPPING_PROVIDER": "shippo",
            "SHIPPING_API_KEY": SecretStr("shippo_live_valid_123456"),
            "SHIPPING_WEBHOOK_SECRET": SecretStr("whsec_ship_valid_123456"),
            "SHIPPING_BASE_URL": "https://api.goshippo.com",
            "MAX_REQUEST_BODY_BYTES": 1024,
            "METRICS_AUTH_TOKEN": SecretStr("metrics-secret-token"),
        }
    )
    app = create_app(hardened)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        # 1. Security headers present
        resp = await client.get("/api/v1/health")
        assert resp.status_code == 200
        assert resp.headers["X-Content-Type-Options"] == "nosniff"
        assert resp.headers["X-Frame-Options"] == "DENY"
        assert "Referrer-Policy" in resp.headers
        assert "Permissions-Policy" in resp.headers

        # 2. Docs & OpenAPI disabled in production
        assert (await client.get("/api/docs")).status_code == 404
        assert (await client.get("/api/openapi.json")).status_code == 404

        # 3. Oversized Content-Length rejected with 413
        oversized = await client.post(
            "/api/v1/health",
            headers={"Content-Length": "4096"},
        )
        assert oversized.status_code == 413

        # 4. /metrics protected by METRICS_AUTH_TOKEN
        assert (await client.get("/metrics")).status_code == 401
        ok_metrics = await client.get(
            "/metrics",
            headers={"Authorization": "Bearer metrics-secret-token"},
        )
        assert ok_metrics.status_code == 200


def test_argon2id_password_hashing_and_complexity() -> None:
    with pytest.raises(ValueError):
        validate_password_strength("Password123!")
    hashed = hash_password("V3ry$tr0ngUn1quePass!")
    assert hashed.startswith("$argon2id$")
    assert verify_password("V3ry$tr0ngUn1quePass!", hashed) is True
    assert verify_password("WrongPass!", hashed) is False
