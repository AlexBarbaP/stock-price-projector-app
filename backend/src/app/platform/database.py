import asyncio
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.platform.settings import Settings


def create_engine(settings: Settings) -> AsyncEngine:
    return create_async_engine(
        settings.sqlalchemy_url,
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={"timeout": settings.db_ready_timeout_seconds},
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def database_is_ready(engine: AsyncEngine, timeout: float) -> bool:
    """Cheap `SELECT 1` with a short timeout. Never raises."""

    async def _ping() -> None:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))

    try:
        await asyncio.wait_for(_ping(), timeout=timeout)
    except Exception:
        return False
    return True


async def transaction(request: Request) -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: one session and one transaction per request.

    Commits when the endpoint returns, rolls back when it raises. Use cases never commit.
    `DbSession` gives it `scope="function"`, so the commit (or rollback) finishes before
    the response is sent: a client never sees a 2xx for data that is not durable, and a
    follow-up request reads the committed state. Pinned by `tests/test_transaction.py`.
    """
    factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    async with factory() as session, session.begin():
        yield session


DbSession = Annotated[AsyncSession, Depends(transaction, scope="function")]
