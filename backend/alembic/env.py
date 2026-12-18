"""Async Alembic environment configuration."""

import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context
from app.ai.approvals import models as _approvals_models  # noqa: F401
from app.ai.memory import models as _memory_models  # noqa: F401
from app.ai.rag import models as _rag_models  # noqa: F401
from app.core.base import Base
from app.core.config import get_settings
from app.modules.addresses import models as _addresses_models  # noqa: F401
from app.modules.auth import models as _auth_models  # noqa: F401
from app.modules.cart import models as _cart_models  # noqa: F401
from app.modules.categories import models as _categories_models  # noqa: F401
from app.modules.inventory import models as _inventory_models  # noqa: F401
from app.modules.orders import models as _orders_models  # noqa: F401
from app.modules.payments import models as _payments_models  # noqa: F401
from app.modules.products import models as _products_models  # noqa: F401
from app.modules.refunds import models as _refunds_models  # noqa: F401
from app.modules.returns import models as _returns_models  # noqa: F401
from app.modules.reviews import models as _reviews_models  # noqa: F401
from app.modules.shipping import models as _shipping_models  # noqa: F401
from app.modules.support import models as _support_models  # noqa: F401
from app.modules.users import models as _users_models  # noqa: F401
from app.modules.wishlist import models as _wishlist_models  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _get_database_url() -> str:
    return get_settings().DATABASE_URL.get_secret_value()


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode without a live database connection."""
    url = _get_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Execute migrations within a synchronous connection callback."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Create an async engine and run migrations asynchronously."""
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = _get_database_url()

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
