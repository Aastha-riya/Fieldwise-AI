"""
Async SQLAlchemy database configuration for FIELDWISE AI.

Exports
-------
engine              : AsyncEngine connected to the configured SQLite file
AsyncSessionLocal   : async session factory (use as an async context manager)
Base                : declarative base for all ORM models
get_db()            : FastAPI dependency that yields a session per request
create_all_tables() : one-shot coroutine called at application startup
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import declarative_base

from backend.config import get_settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

settings = get_settings()

_db_url = settings.DATABASE_URL
# Normalise common Postgres URL schemes for asyncpg if deployed on Render/Railway/Supabase
if _db_url.startswith("postgres://"):
    _db_url = _db_url.replace("postgres://", "postgresql+asyncpg://", 1)
elif _db_url.startswith("postgresql://") and "+asyncpg" not in _db_url:
    _db_url = _db_url.replace("postgresql://", "postgresql+asyncpg://", 1)

_engine_kwargs: dict = {"echo": False, "pool_pre_ping": True}
if _db_url.startswith("sqlite"):
    # SQLite-specific: allow the connection to be used across threads/tasks
    _engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_async_engine(_db_url, **_engine_kwargs)

# ---------------------------------------------------------------------------
# Session factory
# ---------------------------------------------------------------------------

AsyncSessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)

# ---------------------------------------------------------------------------
# Declarative base (imported by all ORM model modules)
# ---------------------------------------------------------------------------

Base = declarative_base()

# ---------------------------------------------------------------------------
# FastAPI dependency
# ---------------------------------------------------------------------------


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield a database session for a single request, then close it.

    Usage in a router::

        @router.get("/example")
        async def example(db: AsyncSession = Depends(get_db)):
            ...
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# ---------------------------------------------------------------------------
# Table creation
# ---------------------------------------------------------------------------


async def create_all_tables() -> None:
    """Create all ORM-mapped tables in the database if they do not exist yet.

    This is intentionally idempotent: calling it on an already-initialised
    database is safe (``checkfirst=True`` is the SQLAlchemy default for
    ``CREATE TABLE IF NOT EXISTS``).

    Import all model modules before calling this function so that their
    mapped classes are registered on ``Base.metadata``.
    """
    # Import model modules here to ensure their classes are registered on Base
    # before metadata.create_all() is called.  Circular-import-safe because
    # the imports happen inside this function body.
    import backend.models.task  # noqa: F401
    import backend.models.evidence  # noqa: F401
    import backend.models.validation  # noqa: F401
    import backend.models.agent  # noqa: F401
    import backend.models.dossier  # noqa: F401
    import backend.models.escalation  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    logger.info("Database tables verified / created.")
