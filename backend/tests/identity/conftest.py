"""Fixtures for identity tests that need the migrated `identity` schema."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.platform.app_factory import create_app
from app.platform.clock import FixedClock
from app.platform.settings import Settings

START = datetime(2026, 11, 23, 9, 30, tzinfo=UTC)


@pytest.fixture
async def engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:
    """Engine on a migrated database whose identity tables start empty."""
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(text("TRUNCATE identity.account, identity.session"))
    yield eng
    await eng.dispose()


@pytest.fixture
def clock() -> FixedClock:
    """The app's Clock; tests move it with `advance`."""
    return FixedClock(START)


@pytest.fixture
def app(engine: AsyncEngine, migrated_url: str, clock: FixedClock) -> FastAPI:
    """The app on an empty identity schema, with the injected `clock`."""
    return create_app(Settings(db_password="test", database_url=migrated_url), clock=clock)


@pytest.fixture
async def api(app: FastAPI) -> AsyncIterator[AsyncClient]:
    """API client for `app`. https so a `Secure` cookie is sent back."""
    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="https://test",
    ) as c:
        yield c
