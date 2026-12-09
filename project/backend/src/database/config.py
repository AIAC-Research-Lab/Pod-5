"""Database configuration helpers for the Insurance Claim Processing Agent.

Reads connection settings from environment variables and ensures that all
database URLs use an asynchronous SQLAlchemy 2.0 driver:
- ``sqlite+aiosqlite://`` for local development and testing
- ``postgresql+asyncpg://`` for production
"""

from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_SQLITE_URL = "sqlite+aiosqlite:///./insurance_claims.db"

_ASYNC_URL_PREFIXES = (
    "sqlite+aiosqlite://",
    "postgresql+asyncpg://",
)


@dataclass(frozen=True)
class DatabaseSettings:
    """Immutable database configuration loaded from the environment."""

    url: str
    echo: bool = False

    @property
    def is_sqlite(self) -> bool:
        """Return True when the configured URL targets SQLite."""
        return is_sqlite_url(self.url)

    @property
    def is_in_memory_sqlite(self) -> bool:
        """Return True when the configured URL targets an in-memory SQLite DB."""
        return is_in_memory_sqlite_url(self.url)

    @property
    def is_postgres(self) -> bool:
        """Return True when the configured URL targets PostgreSQL."""
        return is_postgres_url(self.url)


def normalize_database_url(raw_url: str) -> str:
    """Normalize a database URL so it uses a supported async SQLAlchemy driver.

    Converts common sync URL prefixes into their async equivalents:
    - ``sqlite://`` -> ``sqlite+aiosqlite://``
    - ``postgres://`` / ``postgresql://`` -> ``postgresql+asyncpg://``

    Raises:
        ValueError: If the URL is empty or uses an unsupported driver/dialect.
    """
    url = raw_url.strip()
    if not url:
        raise ValueError("DATABASE_URL cannot be empty.")

    if url.startswith("sqlite+aiosqlite://") or url.startswith("postgresql+asyncpg://"):
        return url

    if url.startswith("sqlite://"):
        return url.replace("sqlite://", "sqlite+aiosqlite://", 1)

    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+asyncpg://", 1)

    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)

    raise ValueError(
        "Unsupported database URL scheme. Expected one of "
        f"{', '.join(_ASYNC_URL_PREFIXES)} (or sqlite:///postgresql://)."
    )


def get_database_url() -> str:
    """Return the normalized async database URL from ``DATABASE_URL``.

    Falls back to ``DEFAULT_SQLITE_URL`` when ``DATABASE_URL`` is unset or blank.
    """
    raw_url = os.getenv("DATABASE_URL", "").strip()
    if not raw_url:
        return DEFAULT_SQLITE_URL
    return normalize_database_url(raw_url)


def get_database_settings() -> DatabaseSettings:
    """Load database settings from environment variables."""
    echo_raw = os.getenv("DB_ECHO", "false").strip().lower()
    echo = echo_raw in {"1", "true", "yes", "on"}
    return DatabaseSettings(url=get_database_url(), echo=echo)


def is_sqlite_url(url: str) -> bool:
    """Return True if *url* uses the async SQLite dialect."""
    return url.startswith("sqlite+aiosqlite://")


def is_in_memory_sqlite_url(url: str) -> bool:
    """Return True if *url* points to an in-memory SQLite database."""
    if not is_sqlite_url(url):
        return False
    lowered = url.lower()
    return ":memory:" in lowered or "mode=memory" in lowered


def is_postgres_url(url: str) -> bool:
    """Return True if *url* uses the async PostgreSQL dialect."""
    return url.startswith("postgresql+asyncpg://")
