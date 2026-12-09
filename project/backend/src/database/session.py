"""Asynchronous SQLAlchemy 2.0 engine and session management.

Provides:
- A reusable ``AsyncEngine`` factory and singleton accessor
- A reusable ``async_sessionmaker`` factory
- Async session dependency (``get_db``) and context manager (``get_session``)
- Clean engine disposal on application shutdown (``dispose_engine``)
"""

from __future__ import annotations

from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from .config import (
    get_database_settings,
    is_in_memory_sqlite_url,
    is_postgres_url,
    is_sqlite_url,
    normalize_database_url,
)

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def _build_engine_kwargs(database_url: str, echo: bool) -> dict[str, Any]:
    """Build dialect-appropriate keyword arguments for ``create_async_engine``."""
    kwargs: dict[str, Any] = {"echo": echo}

    if is_sqlite_url(database_url):
        # Allow aiosqlite connections to be used safely across async tasks.
        kwargs["connect_args"] = {"check_same_thread": False}
        if is_in_memory_sqlite_url(database_url):
            # Keep one shared connection so all sessions see the same in-memory DB.
            kwargs["poolclass"] = StaticPool
    elif is_postgres_url(database_url):
        # Verify connections before checkout to handle idle/dropped DB connections.
        kwargs["pool_pre_ping"] = True

    return kwargs


def create_async_db_engine(
    database_url: str | None = None,
    *,
    echo: bool | None = None,
) -> AsyncEngine:
    """Create a configured SQLAlchemy ``AsyncEngine``.

    Args:
        database_url: Optional database URL. When omitted, reads ``DATABASE_URL``
            from the environment (defaulting to local SQLite).
        echo: Optional SQL logging flag. When omitted, reads ``DB_ECHO``.
    """
    settings = get_database_settings()
    resolved_url = (
        normalize_database_url(database_url)
        if database_url is not None
        else settings.url
    )
    resolved_echo = settings.echo if echo is None else echo

    engine_kwargs = _build_engine_kwargs(resolved_url, resolved_echo)
    engine = create_async_engine(resolved_url, **engine_kwargs)

    if is_sqlite_url(resolved_url):
        @event.listens_for(engine.sync_engine, "connect")
        def _enable_sqlite_foreign_keys(
            dbapi_connection: Any,
            _connection_record: Any,
        ) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def create_session_factory(
    bind_engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    """Create a reusable ``async_sessionmaker`` bound to *bind_engine*."""
    return async_sessionmaker(
        bind=bind_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


def get_engine() -> AsyncEngine:
    """Return the shared application ``AsyncEngine``, creating it on first use."""
    global _engine
    if _engine is None:
        _engine = create_async_db_engine()
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Return the shared ``async_sessionmaker``, creating it on first use."""
    global _session_factory
    if _session_factory is None:
        _session_factory = create_session_factory(get_engine())
    return _session_factory


async def dispose_engine() -> None:
    """Dispose the shared ``AsyncEngine`` and reset cached factories.

    Call this during application shutdown (e.g., FastAPI lifespan teardown)
    to cleanly close all pooled database connections.
    """
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _session_factory = None


@asynccontextmanager
async def get_session(
    session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> AsyncIterator[AsyncSession]:
    """Async context manager yielding an ``AsyncSession`` with cleanup.

    Rolls back the transaction if an unhandled exception occurs and always
    closes the session when exiting the context.
    """
    factory = session_factory or get_session_factory()
    async with factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI-compatible async dependency providing a scoped ``AsyncSession``."""
    async with get_session() as session:
        yield session
