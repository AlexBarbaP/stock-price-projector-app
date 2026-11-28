"""The Symbol repository, the outbox and the published interface on real Postgres."""

from collections.abc import AsyncGenerator, AsyncIterator, Generator
from contextlib import asynccontextmanager, contextmanager
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import event, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.marketdata.adapters.inbound.api import SqlMarketdataApi
from app.marketdata.adapters.outbound.backfill_units import SqlBackfillUnits
from app.marketdata.adapters.outbound.symbol_units import SqlSymbolUnits
from app.marketdata.adapters.outbound.symbols import SqlSymbolRepository
from app.marketdata.application.api import PricesUpdated, SymbolAdded
from app.marketdata.application.commands.add_symbol import AddSymbol
from app.marketdata.application.commands.backfill_price_history import (
    BackfillPriceHistory,
    InFlightBackfills,
)
from app.marketdata.application.errors import SymbolAlreadyAddedError
from app.marketdata.application.ports.outbound.symbol_units import SymbolScope
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.symbol import BackfillState, Symbol
from app.marketdata.domain.trading_calendar import TradingCalendar
from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId
from tests.marketdata.fakes import EUR, FAKE_ISIN, OTHER_FAKE_ISIN, FakeMarketDataProvider, listing

AT = datetime(2026, 11, 24, 9, 30, tzinfo=UTC)


@pytest.fixture
async def factory(
    marketdata_engine: AsyncEngine,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    yield async_sessionmaker(marketdata_engine, expire_on_commit=False)


def _symbol(n: int, isin: str = FAKE_ISIN, ticker: str = "FAKE.DE") -> Symbol:
    return Symbol(SymbolId(UUID(int=n)), ISIN(isin), "XETR", ticker, f"Fund {n}", EUR)


async def _outbox_count(engine: AsyncEngine) -> int:
    async with engine.connect() as conn:
        return (await conn.execute(text("SELECT count(*) FROM marketdata.outbox"))).scalar_one()


class _FailingPublisher:
    """Writes the event, then fails: the symbol written before it must roll back with it."""

    def __init__(self, real: Any) -> None:
        self._real = real

    async def publish(self, event: Any) -> None:
        await self._real.publish(event)
        raise RuntimeError("publish failed")


class _FailingUnits(SqlSymbolUnits):
    @asynccontextmanager
    async def begin(self) -> AsyncGenerator[SymbolScope]:
        async with super().begin() as scope:
            yield replace(scope, publisher=_FailingPublisher(scope.publisher))


async def test_a_failed_add_leaves_no_symbol_and_no_outbox_row(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    add = AddSymbol(
        FakeMarketDataProvider(listing()),
        _FailingUnits(factory),
        FixedClock(AT),
        SequentialIdGenerator(),
    )

    with pytest.raises(RuntimeError):
        await add(ISIN(FAKE_ISIN), "XETR", "FAKE.DE")

    async with marketdata_engine.connect() as conn:
        symbols = (await conn.execute(text("SELECT count(*) FROM marketdata.symbol"))).scalar_one()
    assert (symbols, await _outbox_count(marketdata_engine)) == (0, 0)


async def test_a_committed_add_writes_the_symbol_and_its_event_together(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    add = AddSymbol(
        FakeMarketDataProvider(listing()),
        SqlSymbolUnits(factory),
        FixedClock(AT),
        SequentialIdGenerator(),
    )
    await add(ISIN(FAKE_ISIN), "XETR", "FAKE.DE")

    async with marketdata_engine.connect() as conn:
        rows = (await conn.execute(text("SELECT event_type, payload FROM marketdata.outbox"))).all()
    [(event_type, payload)] = rows
    assert event_type == SymbolAdded.event_type
    assert payload["ticker"] == "FAKE.DE"


async def test_the_unique_constraint_backs_the_duplicate_check(
    factory: async_sessionmaker[AsyncSession],
):
    async with factory() as session, session.begin():
        await SqlSymbolRepository(session).add(_symbol(1))

    with pytest.raises(SymbolAlreadyAddedError):
        async with factory() as session, session.begin():
            await SqlSymbolRepository(session).add(_symbol(2))


async def test_the_database_itself_refuses_a_duplicate_listing(
    marketdata_engine: AsyncEngine,
):
    insert = text(
        "INSERT INTO marketdata.symbol (id, isin, exchange, ticker, name, currency,"
        " backfill_state) VALUES (:id, :isin, 'XETR', 'FAKE.DE', 'n', 'EUR', 'pending')"
    )
    async with marketdata_engine.begin() as conn:
        await conn.execute(insert, {"id": UUID(int=1), "isin": FAKE_ISIN})
    with pytest.raises(IntegrityError):
        async with marketdata_engine.begin() as conn:
            await conn.execute(insert, {"id": UUID(int=2), "isin": FAKE_ISIN})


@contextmanager
def _counting_statements(engine: AsyncEngine) -> Generator[list[str]]:
    seen: list[str] = []

    def record(conn: Any, cursor: Any, statement: str, *args: Any) -> None:
        seen.append(statement)

    event.listen(engine.sync_engine, "before_cursor_execute", record)
    try:
        yield seen
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", record)


async def test_added_symbol_ids_and_summaries_are_one_query_each(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    async with factory() as session, session.begin():
        repo = SqlSymbolRepository(session)
        await repo.add(_symbol(1))
        await repo.add(_symbol(2, OTHER_FAKE_ISIN, "OTHER.DE"))
    api = SqlMarketdataApi(factory, FixedClock(AT))
    one, unknown = SymbolId(UUID(int=1)), SymbolId(UUID(int=99))

    with _counting_statements(marketdata_engine) as ids_statements:
        ids = await api.added_symbol_ids()
    with _counting_statements(marketdata_engine) as summary_statements:
        summaries = await api.symbol_summaries([one, unknown])

    assert len(ids_statements) == 1
    assert len(summary_statements) == 1
    assert set(ids) == {one, SymbolId(UUID(int=2))}
    assert set(summaries) == {one}
    summary = summaries[one]
    assert (summary.isin, summary.exchange, summary.ticker) == (ISIN(FAKE_ISIN), "XETR", "FAKE.DE")
    assert (summary.name, summary.currency) == ("Fund 1", EUR)
    assert summary.backfill_state is BackfillState.PENDING


async def test_find_symbols_by_isins_is_one_query_and_groups_by_isin(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    async with factory() as session, session.begin():
        repo = SqlSymbolRepository(session)
        await repo.add(_symbol(1))
        await repo.add(_symbol(2, FAKE_ISIN, "SECOND.DE"))
        await repo.add(_symbol(3, OTHER_FAKE_ISIN, "OTHER.DE"))
    api = SqlMarketdataApi(factory, FixedClock(AT))
    unknown = ISIN("ZZTEST000012")

    with _counting_statements(marketdata_engine) as statements:
        found = await api.find_symbols_by_isins([ISIN(FAKE_ISIN), unknown, ISIN(OTHER_FAKE_ISIN)])

    assert len(statements) == 1
    assert set(found) == {ISIN(FAKE_ISIN), ISIN(OTHER_FAKE_ISIN)}
    assert [s.symbol_id for s in found[ISIN(FAKE_ISIN)]] == [
        SymbolId(UUID(int=1)),
        SymbolId(UUID(int=2)),
    ]
    assert found[ISIN(OTHER_FAKE_ISIN)][0].ticker == "OTHER.DE"
    assert dict(await api.find_symbols_by_isins([])) == {}


async def test_summaries_of_no_ids_is_empty(factory: async_sessionmaker[AsyncSession]):
    assert dict(await SqlMarketdataApi(factory, FixedClock(AT)).symbol_summaries([])) == {}


async def test_a_backfill_on_postgres_stores_prices_and_publishes_prices_updated_with_the_write(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    async with factory() as session, session.begin():
        await SqlSymbolRepository(session).add(_symbol(1))
    history = [
        PriceBar(date(2010, 5, 3), Decimal("10.0000")),
        PriceBar(date(2026, 11, 20), Decimal("42.1234")),
    ]
    backfill = BackfillPriceHistory(
        FakeMarketDataProvider(history=history),
        SqlBackfillUnits(factory, lambda: None),
        FixedClock(AT),
        SequentialIdGenerator(),
        TradingCalendar(),
        InFlightBackfills(),
    )

    await backfill(SymbolId(UUID(int=1)))
    await backfill(SymbolId(UUID(int=1)))

    async with factory() as session, session.begin():
        symbol = await SqlSymbolRepository(session).get(SymbolId(UUID(int=1)))
    assert symbol is not None
    assert symbol.backfill_state is BackfillState.COMPLETE
    assert (symbol.first_trading_date, symbol.backfill_finished_at) == (date(2010, 5, 3), AT)
    async with marketdata_engine.connect() as conn:
        prices = (
            await conn.execute(text("SELECT count(*) FROM marketdata.price_daily"))
        ).scalar_one()
        events = (
            (await conn.execute(text("SELECT event_type FROM marketdata.outbox"))).scalars().all()
        )
    assert prices == 2
    assert list(events) == [PricesUpdated.event_type]
