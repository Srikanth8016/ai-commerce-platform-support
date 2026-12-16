"""Unit tests for DatabaseManager and async session dependency."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.core.database import DatabaseManager, db_manager, get_db_session
from app.core.exceptions import ServiceUnavailableError


@pytest.mark.asyncio
async def test_database_manager_init_and_dispose(
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify engine creation flags (pool_pre_ping) and clean disposal."""
    fake_engine = MagicMock()
    fake_engine.dispose = AsyncMock()
    create_engine_mock = MagicMock(return_value=fake_engine)
    monkeypatch.setattr("app.core.database.create_async_engine", create_engine_mock)

    manager = DatabaseManager()
    manager.init(test_settings)

    create_engine_mock.assert_called_once()
    kwargs = create_engine_mock.call_args.kwargs
    assert kwargs["pool_pre_ping"] is True
    assert kwargs["pool_size"] == test_settings.DB_POOL_SIZE
    assert kwargs["max_overflow"] == test_settings.DB_MAX_OVERFLOW
    assert manager.session_factory is not None

    await manager.close()
    fake_engine.dispose.assert_awaited_once()
    assert manager.engine is None
    assert manager.session_factory is None


@pytest.mark.asyncio
async def test_session_commits_on_success_and_rolls_back_on_error() -> None:
    """Verify transaction boundary commits cleanly and rolls back on failure."""
    fake_session = AsyncMock()
    fake_session.in_transaction = MagicMock(return_value=True)

    fake_ctx = AsyncMock()
    fake_ctx.__aenter__.return_value = fake_session
    fake_ctx.__aexit__.return_value = False

    manager = DatabaseManager()
    manager._session_factory = MagicMock(return_value=fake_ctx)

    async with manager.session() as session:
        assert session is fake_session

    fake_session.commit.assert_awaited_once()
    fake_session.rollback.assert_not_awaited()

    fake_session.commit.reset_mock()
    fake_session.rollback.reset_mock()

    with pytest.raises(RuntimeError, match="boom"):
        async with manager.session():
            raise RuntimeError("boom")

    fake_session.rollback.assert_awaited_once()
    fake_session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_db_session_dependency_requires_initialization(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify get_db_session raises ServiceUnavailableError when uninitialized."""
    monkeypatch.setattr(db_manager, "_session_factory", None)

    with pytest.raises(ServiceUnavailableError):
        async for _ in get_db_session():
            pass


@pytest.mark.asyncio
async def test_database_health_check_states() -> None:
    """Verify check_health handles uninitialized, healthy, and failing DB states."""
    manager = DatabaseManager()
    assert await manager.check_health() is False

    fake_session = AsyncMock()
    fake_ctx = AsyncMock()
    fake_ctx.__aenter__.return_value = fake_session
    fake_ctx.__aexit__.return_value = False
    manager._session_factory = MagicMock(return_value=fake_ctx)

    assert await manager.check_health() is True
    fake_session.execute.assert_awaited_once()

    fake_session.execute.side_effect = SQLAlchemyError("connection lost")
    assert await manager.check_health() is False
