"""Alembic async migration environment.

Connects Alembic directly to ``src.database.Base.metadata`` and resolves the
database URL through ``src.database.get_database_url`` so both SQLite
(``aiosqlite``) and PostgreSQL (``asyncpg``) work consistently.
"""

from __future__ import annotations

import asyncio
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy.engine import Connection

# Ensure backend/ is importable regardless of current working directory.
_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from src.database import (  # noqa: E402
    Base,
    create_async_db_engine,
    get_database_url,
    normalize_database_url,
)

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _resolve_database_url() -> str:
    """Resolve async database URL from Alembic option or ``DATABASE_URL``."""
    configured_url = config.get_main_option("sqlalchemy.url", "").strip()
    if configured_url:
        return normalize_database_url(configured_url)
    return get_database_url()


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode without a live database connection."""
    url = _resolve_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Configure Alembic context on a synchronous connection bridge and run."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        render_as_batch=connection.dialect.name == "sqlite",
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Create an async engine, execute migrations, and dispose cleanly."""
    connectable = create_async_db_engine(_resolve_database_url())
    try:
        async with connectable.connect() as connection:
            await connection.run_sync(do_run_migrations)
    finally:
        await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode using the async SQLAlchemy engine."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
