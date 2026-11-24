"""The request budget on real Postgres: atomic, durable, one row per Amsterdam day."""

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.marketdata.adapters.outbound.provider_notices import OutboxProviderNotices
from app.marketdata.adapters.outbound.request_budget import SqlRequestBudget
from app.marketdata.application.errors import REASON_BUDGET_EXHAUSTED, ProviderUnavailableError
from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator

DAY = date(2026, 11, 24)


@pytest.fixture
async def factory(
    marketdata_engine: AsyncEngine,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    yield async_sessionmaker(marketdata_engine, expire_on_commit=False)


async def test_it_refuses_the_call_after_the_limit_and_resets_on_the_next_day(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    budget = SqlRequestBudget(factory, limit=3)
    assert [await budget.try_consume(DAY) for _ in range(5)] == [True, True, True, False, False]
    assert await budget.try_consume(date(2026, 11, 25)) is True


async def test_the_count_survives_a_restart(factory: async_sessionmaker[AsyncSession]) -> None:
    await SqlRequestBudget(factory, limit=2).try_consume(DAY)
    after_restart = SqlRequestBudget(factory, limit=2)
    assert await after_restart.try_consume(DAY) is True
    assert await after_restart.try_consume(DAY) is False


async def test_concurrent_calls_never_overspend(factory: async_sessionmaker[AsyncSession]) -> None:
    budget = SqlRequestBudget(factory, limit=10)
    granted = await asyncio.gather(*(budget.try_consume(DAY) for _ in range(25)))
    assert sum(granted) == 10
    async with factory() as session:
        used = await session.scalar(
            text("SELECT calls_used FROM marketdata.request_budget WHERE day = :d"), {"d": DAY}
        )
    assert used == 10


async def test_an_announced_unavailability_lands_in_the_outbox_once(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
) -> None:
    notices = OutboxProviderNotices(
        factory,
        FixedClock(datetime(2026, 11, 24, 12, 0, tzinfo=UTC)),
        SequentialIdGenerator(),
        lambda: None,
    )
    refused = ProviderUnavailableError(
        "spent",
        reason=REASON_BUDGET_EXHAUSTED,
        until=datetime(2026, 11, 24, 23, 0, tzinfo=UTC),
        announce=True,
    )

    await notices.unavailable(refused)
    await notices.unavailable(ProviderUnavailableError("again", reason=REASON_BUDGET_EXHAUSTED))

    async with marketdata_engine.connect() as conn:
        types = (
            (await conn.execute(text("SELECT event_type FROM marketdata.outbox"))).scalars().all()
        )
    assert list(types) == ["marketdata.ProviderUnavailable"]
