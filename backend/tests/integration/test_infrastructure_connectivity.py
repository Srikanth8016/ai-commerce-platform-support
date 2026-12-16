"""Integration tests for live PostgreSQL 16 + pgvector and Redis 7 connectivity.

Run these tests only when Docker Compose services are running:
    pytest -m integration
"""

import pytest
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import DatabaseManager
from app.core.redis import RedisManager


@pytest.mark.integration
@pytest.mark.asyncio
async def test_live_postgresql_connectivity_and_pgvector_extension() -> None:
    """Verify live PostgreSQL connection and pgvector extension presence."""
    settings = get_settings()
    manager = DatabaseManager()
    manager.init(settings)

    try:
        assert await manager.check_health() is True
        async with manager.session() as session:
            result = await session.execute(
                text("SELECT extname FROM pg_extension WHERE extname = 'vector'")
            )
            assert result.scalar_one_or_none() == "vector"
    finally:
        await manager.close()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_live_redis_connectivity() -> None:
    """Verify live Redis connection via PING and round-trip key check."""
    settings = get_settings()
    manager = RedisManager()
    manager.init(settings)

    try:
        assert await manager.check_health() is True
        client = manager.get_client()
        key = "phase1:integration:healthcheck"
        await client.set(key, "ok", ex=10)
        assert await client.get(key) == "ok"
        await client.delete(key)
    finally:
        await manager.close()
