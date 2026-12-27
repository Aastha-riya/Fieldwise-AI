"""Shared pytest fixtures for the FIELDWISE AI test suite.

All tests use an isolated in-memory SQLite database — the production
fieldwise.db is never touched.
"""
from __future__ import annotations

import os

# ---------------------------------------------------------------------------
# Set dummy env vars BEFORE any app import so Settings() doesn't fail
# ---------------------------------------------------------------------------
os.environ["GROQ_API_KEY"] = "test-dummy-key-not-real"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["TASK_PACK_PATH"] = ""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from backend.database import Base, get_db
from backend.taskpack.loader import _task_pack_cache  # noqa: F401


# ---------------------------------------------------------------------------
# In-memory engine + session factory used by every test
# ---------------------------------------------------------------------------

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="function")
def anyio_backend():
    return "asyncio"


@pytest_asyncio.fixture()
async def test_engine():
    """Create a fresh in-memory SQLite engine for one test function."""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        echo=False,
    )
    # Register all models
    import backend.models.task  # noqa: F401
    import backend.models.evidence  # noqa: F401
    import backend.models.validation  # noqa: F401
    import backend.models.agent  # noqa: F401
    import backend.models.dossier  # noqa: F401
    import backend.models.escalation  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture()
async def db_session(test_engine):
    """Yield an AsyncSession bound to the test engine."""
    factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )
    async with factory() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture()
async def test_client(test_engine):
    """Return an HTTPX AsyncClient wired to the FastAPI app with the test DB."""
    from backend.main import create_app

    # Clear cached settings / LLM provider so tests start fresh
    from backend.config import get_settings
    get_settings.cache_clear()

    app = create_app()

    # Override the get_db dependency to use our test engine
    factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )

    async def _override_get_db():
        async with factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()

    app.dependency_overrides[get_db] = _override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client
