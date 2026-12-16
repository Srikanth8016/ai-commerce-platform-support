"""Unit tests for FastAPI initialization, middleware, exceptions, and health probes."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.v1.health import get_db_manager, get_redis_manager
from app.core.config import Settings
from app.core.exceptions import BadRequestError
from app.main import create_app


class _FakeManager:
    def __init__(self, healthy: bool) -> None:
        self._healthy = healthy

    async def check_health(self) -> bool:
        return self._healthy


@pytest.mark.asyncio
async def test_app_initialization_and_lifespan(
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify create_app initializes and cleans up DB and Redis during lifespan."""
    mock_db = MagicMock()
    mock_db.init = MagicMock()
    mock_db.close = AsyncMock()
    mock_redis = MagicMock()
    mock_redis.init = MagicMock()
    mock_redis.close = AsyncMock()

    monkeypatch.setattr("app.main.db_manager", mock_db)
    monkeypatch.setattr("app.main.redis_manager", mock_redis)

    app = create_app(settings=test_settings)
    assert app.title == test_settings.APP_NAME

    async with app.router.lifespan_context(app):
        mock_db.init.assert_called_once_with(test_settings)
        mock_redis.init.assert_called_once_with(test_settings)

    mock_redis.close.assert_awaited_once()
    mock_db.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_health_endpoint_and_request_id_header(test_settings: Settings) -> None:
    """Verify GET /api/v1/health returns ok and attaches X-Request-ID."""
    app = create_app(settings=test_settings)
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/health",
            headers={"X-Request-ID": "req-test-123"},
        )

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-ID"] == "req-test-123"


@pytest.mark.asyncio
async def test_ready_endpoint_all_healthy(test_settings: Settings) -> None:
    """Verify GET /api/v1/ready returns 200 when both PostgreSQL and Redis succeed."""
    app = create_app(settings=test_settings)
    app.dependency_overrides[get_db_manager] = lambda: _FakeManager(True)
    app.dependency_overrides[get_redis_manager] = lambda: _FakeManager(True)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "ok", "redis": "ok"},
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("db_ok", "redis_ok", "expected_db", "expected_redis"),
    [
        (False, True, "error", "ok"),
        (True, False, "ok", "error"),
        (False, False, "error", "error"),
    ],
)
async def test_ready_endpoint_dependency_failure(
    test_settings: Settings,
    db_ok: bool,
    redis_ok: bool,
    expected_db: str,
    expected_redis: str,
) -> None:
    """Verify GET /api/v1/ready returns 503 and identifies failing dependencies."""
    app = create_app(settings=test_settings)
    app.dependency_overrides[get_db_manager] = lambda: _FakeManager(db_ok)
    app.dependency_overrides[get_redis_manager] = lambda: _FakeManager(redis_ok)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"database": expected_db, "redis": expected_redis},
    }


@pytest.mark.asyncio
async def test_centralized_exception_handler_formats_errors(
    test_settings: Settings,
) -> None:
    """Verify AppError is serialized cleanly with request_id."""
    app = create_app(settings=test_settings)

    @app.get("/api/v1/_test-error")
    async def _raise_error() -> None:
        raise BadRequestError("Invalid test payload", details={"field": "sku"})

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/_test-error",
            headers={"X-Request-ID": "err-trace-1"},
        )

    assert response.status_code == 400
    assert response.json() == {
        "error": {
            "code": "bad_request",
            "message": "Invalid test payload",
            "details": {"field": "sku"},
        },
        "request_id": "err-trace-1",
    }
