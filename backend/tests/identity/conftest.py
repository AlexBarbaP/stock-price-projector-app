"""Fixtures for identity tests that need the migrated `identity` schema."""

import asyncio
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.platform.app_factory import create_app
from app.platform.migrate import run_migrations
from app.platform.settings import Settings

DATABASE = "identitytest"


@pytest.fixture(scope="session")
async def migrated_url(postgres_url: str) -> str:
    admin = create_async_engine(postgres_url, isolation_level="AUTOCOMMIT")
    async with admin.connect() as conn:
        await conn.execute(text(f"DROP DATABASE IF EXISTS {DATABASE}"))
        await conn.execute(text(f"CREATE DATABASE {DATABASE}"))
    await admin.dispose()
    url = make_url(postgres_url).set(database=DATABASE).render_as_string(hide_password=False)
    await asyncio.to_thread(run_migrations, url)
    return url


@pytest.fixture
async def engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:
    """Engine on a migrated database whose identity tables start empty."""
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(text("TRUNCATE identity.account"))
    yield eng
    await eng.dispose()


@pytest.fixture
async def api(engine: AsyncEngine, migrated_url: str) -> AsyncIterator[AsyncClient]:
    """API client on an empty identity schema. https so a `Secure` cookie is sent back."""
    app = create_app(Settings(db_password="test", database_url=migrated_url))
    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="https://test",
    ) as c:
        yield c
