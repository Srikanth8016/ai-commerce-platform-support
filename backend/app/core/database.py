"""Asynchronous SQLAlchemy 2.x engine, session management, and health checks."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings
from app.core.exceptions import ServiceUnavailableError
from app.core.logging import get_logger

logger = get_logger(__name__)


class DatabaseManager:
    """Manages the async SQLAlchemy engine lifecycle and session creation."""

    def __init__(self) -> None:
        self._engine: AsyncEngine | None = None
        self._session_factory: async_sessionmaker[AsyncSession] | None = None

    @property
    def engine(self) -> AsyncEngine | None:
        """Return the configured async engine if initialized."""
        return self._engine

    @property
    def session_factory(self) -> async_sessionmaker[AsyncSession] | None:
        """Return the configured async session factory if initialized."""
        return self._session_factory

    def init(self, settings: Settings) -> None:
        """Initialize the async engine and session maker from application settings."""
        if self._engine is not None:
            return

        db_cfg = settings.database
        self._engine = create_async_engine(
            db_cfg.url.get_secret_value(),
            pool_pre_ping=True,
            pool_size=db_cfg.pool_size,
            max_overflow=db_cfg.max_overflow,
            pool_timeout=db_cfg.pool_timeout,
            pool_recycle=db_cfg.pool_recycle,
            echo=db_cfg.echo,
        )
        self._session_factory = async_sessionmaker(
            bind=self._engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
        logger.info(
            "database_engine_initialized",
            pool_size=db_cfg.pool_size,
            max_overflow=db_cfg.max_overflow,
            pool_pre_ping=True,
        )

    async def close(self) -> None:
        """Dispose the async engine and release pooled database connections."""
        if self._engine is None:
            return

        await self._engine.dispose()
        self._engine = None
        self._session_factory = None
        logger.info("database_engine_disposed")

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        """Yield an AsyncSession wrapped in an explicit commit/rollback boundary."""
        if self._session_factory is None:
            raise ServiceUnavailableError("Database session factory is not initialized.")

        async with self._session_factory() as db_session:
            try:
                yield db_session
                if db_session.in_transaction():
                    await db_session.commit()
            except Exception:
                if db_session.in_transaction():
                    await db_session.rollback()
                raise

    async def check_health(self) -> bool:
        """Verify PostgreSQL connectivity via a lightweight SELECT 1 query."""
        if self._session_factory is None:
            logger.warning("database_health_check_uninitialized")
            return False

        try:
            async with self._session_factory() as db_session:
                await db_session.execute(text("SELECT 1"))
            return True
        except (SQLAlchemyError, OSError) as exc:
            logger.warning(
                "database_health_check_failed",
                exc_type=type(exc).__name__,
            )
            return False


db_manager = DatabaseManager()


async def get_db_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding a transaction-scoped AsyncSession."""
    async with db_manager.session() as session:
        yield session
