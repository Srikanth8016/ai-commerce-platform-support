"""Unit tests for RedisManager lifecycle and health checking."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from redis.exceptions import RedisError

from app.core.config import Settings
from app.core.exceptions import ServiceUnavailableError
from app.core.redis import RedisManager


@pytest.mark.asyncio
async def test_redis_manager_init_and_close(
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify async Redis initialization and connection cleanup."""
    fake_client = MagicMock()
    fake_client.aclose = AsyncMock()
    from_url_mock = MagicMock(return_value=fake_client)
    monkeypatch.setattr("app.core.redis.Redis.from_url", from_url_mock)

    manager = RedisManager()
    with pytest.raises(ServiceUnavailableError):
        manager.get_client()

    manager.init(test_settings)
    from_url_mock.assert_called_once()
    assert manager.get_client() is fake_client

    await manager.close()
    fake_client.aclose.assert_awaited_once()
    assert manager.client is None


@pytest.mark.asyncio
async def test_redis_health_check_states() -> None:
    """Verify Redis check_health handles uninitialized, ok, and RedisError states."""
    manager = RedisManager()
    assert await manager.check_health() is False

    fake_client = MagicMock()
    fake_client.ping = AsyncMock(return_value=True)
    manager._client = fake_client

    assert await manager.check_health() is True
    fake_client.ping.assert_awaited_once()

    fake_client.ping.side_effect = RedisError("timeout")
    assert await manager.check_health() is False
