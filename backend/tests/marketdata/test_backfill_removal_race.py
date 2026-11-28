"""A backfill racing RemoveSymbol, two real Postgres sessions (the locking the use cases rely on).

`RemoveSymbol` deletes the Symbol row and its prices; the backfill writes its result under a
`FOR UPDATE` lock on that row. Whoever comes second waits for the first to commit, so a removed
Symbol never keeps price rows or a `PricesUpdated` event.
"""

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.marketdata.adapters.outbound.backfill_units import SqlBackfillUnits
from app.marketdata.adapters.outbound.prices import SqlPriceStore
from app.marketdata.adapters.outbound.quotes import SqlQuoteStore
from app.marketdata.adapters.outbound.symbols import SqlSymbolRepository
from app.marketdata.application.commands.backfill_price_history import (
    BackfillPriceHistory,
    InFlightBackfills,
)
from app.marketdata.application.commands.remove_symbol import RemoveSymbol
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.symbol import Symbol
from app.marketdata.domain.trading_calendar import TradingCalendar
from app.platform.clock import FixedClock
from app.platform.events.outbox import OutboxEventPublisher
from app.platform.ids import SequentialIdGenerator
from app.platform.symbol_lock import SqlSymbolLock
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId
from tests.marketdata.fakes import EUR, FAKE_ISIN, FakeMarketDataProvider, FakeSymbolUsage

AT = datetime(2026, 11, 24, 9, 30, tzinfo=UTC)
SYMBOL_ID = SymbolId(UUID(int=1))
HISTORY = [PriceBar(date(2026, 11, 20), Decimal("42.1234"))]
PAUSE = 0.3


@pytest.fixture
async def factory(
    marketdata_engine: AsyncEngine,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    factory = async_sessionmaker(marketdata_engine, expire_on_commit=False)
    async with factory() as session, session.begin():
        await SqlSymbolRepository(session).add(
            Symbol(SYMBOL_ID, ISIN(FAKE_ISIN), "XETR", "FAKE.DE", "Fund", EUR)
        )
    yield factory


def _backfill(factory: async_sessionmaker[AsyncSession]) -> BackfillPriceHistory:
    return BackfillPriceHistory(
        FakeMarketDataProvider(history=HISTORY),
        SqlBackfillUnits(factory, lambda: None),
        FixedClock(AT),
        SequentialIdGenerator(),
        TradingCalendar(),
        InFlightBackfills(),
    )


def _remove(session: AsyncSession) -> RemoveSymbol:
    return RemoveSymbol(
        SqlSymbolRepository(session),
        SqlPriceStore(session),
        SqlQuoteStore(session),
        OutboxEventPublisher(session, "marketdata"),
        FixedClock(AT),
        SequentialIdGenerator(),
        FakeSymbolUsage(),
        SqlSymbolLock(session),
    )


_COUNTS = {
    "symbol": "SELECT count(*) FROM marketdata.symbol",
    "price_daily": "SELECT count(*) FROM marketdata.price_daily",
    "quoted_fill_attempt": "SELECT count(*) FROM marketdata.quoted_fill_attempt",
}


async def _count(engine: AsyncEngine, table: str) -> int:
    async with engine.connect() as conn:
        return (await conn.execute(text(_COUNTS[table]))).scalar_one()


async def test_a_backfill_waits_for_an_uncommitted_removal_and_then_stores_nothing(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    async with factory() as session, session.begin():
        await _remove(session)(SYMBOL_ID)  # deleted, not yet committed
        backfill = asyncio.create_task(_backfill(factory)(SYMBOL_ID))
        await asyncio.sleep(PAUSE)
        assert not backfill.done()  # blocked on the row lock

    async with asyncio.timeout(5):
        await backfill

    assert await _count(marketdata_engine, "symbol") == 0
    assert await _count(marketdata_engine, "price_daily") == 0
    async with marketdata_engine.connect() as conn:
        types = (await conn.execute(text("SELECT event_type FROM marketdata.outbox"))).scalars()
        assert list(types) == ["marketdata.SymbolRemoved"]


async def test_a_removal_waits_for_a_backfill_writing_and_then_deletes_its_prices(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    async with factory() as writer, writer.begin():
        locked = await SqlSymbolRepository(writer).get(SYMBOL_ID, for_update=True)
        assert locked is not None
        await SqlPriceStore(writer).upsert(SYMBOL_ID, HISTORY)  # the backfill's write
        await SqlPriceStore(writer).mark_quoted_fill_attempted(SYMBOL_ID, HISTORY[-1].day)
        removal = asyncio.create_task(_removal(factory))
        await asyncio.sleep(PAUSE)
        assert not removal.done()  # blocked on the row lock

    async with asyncio.timeout(5):
        await removal

    assert await _count(marketdata_engine, "symbol") == 0
    assert await _count(marketdata_engine, "price_daily") == 0
    assert await _count(marketdata_engine, "quoted_fill_attempt") == 0


async def _removal(factory: async_sessionmaker[AsyncSession]) -> None:
    async with factory() as session, session.begin():
        await _remove(session)(SYMBOL_ID)
