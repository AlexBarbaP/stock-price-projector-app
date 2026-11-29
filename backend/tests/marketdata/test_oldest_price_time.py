"""The oldest last-price time over every Symbol: one aggregate read behind ListSymbols."""

from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import cast
from uuid import UUID

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.marketdata.adapters.outbound.prices import SqlPriceStore
from app.marketdata.adapters.outbound.quotes import SqlPriceReader, SqlQuoteStore
from app.marketdata.adapters.outbound.tables import SymbolRow
from app.marketdata.application.ports.outbound.price_reader import PriceReader
from app.marketdata.application.queries.list_symbols import ListSymbols
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.quote import Quote
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from tests.marketdata.fakes import EUR
from tests.marketdata.test_quotes import NOON, World
from tests.support.n_plus_one import query_budget

ONE, TWO, THREE = (SymbolId(UUID(int=n)) for n in (1, 2, 3))
FRIDAY = date(2026, 11, 20)
FRIDAY_CLOSE = datetime(2026, 11, 20, 16, 30, tzinfo=UTC)  # 17:30 Amsterdam (CET)


async def _register(session: AsyncSession, *ids: SymbolId) -> None:
    for symbol_id in ids:
        session.add(
            SymbolRow(
                id=symbol_id.value,
                isin=f"XX{symbol_id.value.int:010d}",
                exchange="XETR",
                ticker=f"T{symbol_id.value.int}.DE",
                name="Fund",
                currency="EUR",
                first_trading_date=None,
                backfill_state="pending",
                backfill_finished_at=None,
            )
        )
    await session.flush()


def _quote(as_of: datetime) -> Quote:
    return Quote(Money(Decimal("10.0000"), EUR), as_of, as_of)


# --- use case seam ---


async def test_the_list_reads_the_last_prices_of_the_page_only_and_the_oldest_in_one_read():
    w = World()
    for n, ticker in enumerate(["A.DE", "B.DE", "C.DE"], start=1):
        await w.add_symbol(n, ticker)
        w.quotes.rows[SymbolId(UUID(int=n))] = _quote(NOON - timedelta(hours=n))
    query = ListSymbols(w.reader, w.latest(), cast(PriceReader, w.price_reader))

    page = await query(cursor=None, limit=2)

    assert [i.latest_price is not None for i in page.items] == [True, True]
    assert w.price_reader.read_ids == [[ONE, TWO]]
    assert w.price_reader.oldest_reads == 1
    assert page.prices_as_of == NOON - timedelta(hours=3)


async def test_the_list_of_no_symbols_has_no_prices_as_of():
    w = World()
    query = ListSymbols(w.reader, w.latest(), cast(PriceReader, w.price_reader))

    page = await query(cursor=None, limit=5)

    assert (page.items, page.prices_as_of) == ([], None)


# --- SQL adapter ---


@pytest.fixture
async def factory(
    marketdata_engine: AsyncEngine,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    yield async_sessionmaker(marketdata_engine, expire_on_commit=False)


async def _oldest(factory: async_sessionmaker[AsyncSession]) -> datetime | None:
    async with factory() as session, session.begin():
        return await SqlPriceReader(session).oldest_as_of()


async def test_no_prices_at_all_give_no_oldest_time(factory: async_sessionmaker[AsyncSession]):
    assert await _oldest(factory) is None


async def test_the_oldest_is_the_minimum_over_each_symbols_newer_of_quote_and_close(
    factory: async_sessionmaker[AsyncSession],
):
    async with factory() as session, session.begin():
        await _register(session, ONE, TWO, THREE)
        prices, quotes = SqlPriceStore(session), SqlQuoteStore(session)
        # ONE: a quote 3 days newer than its close, so the quote counts.
        await prices.upsert(ONE, [PriceBar(FRIDAY, Decimal("9.0000"))])
        await quotes.save_many({ONE: _quote(FRIDAY_CLOSE + timedelta(days=3))})
        # TWO: a quote older than its close, so the close (17:30 Amsterdam) counts.
        await prices.upsert(TWO, [PriceBar(FRIDAY, Decimal("9.0000"))])
        await quotes.save_many({TWO: _quote(FRIDAY_CLOSE - timedelta(days=2))})
        # THREE: a close from the day before, nothing else: the oldest.
        await prices.upsert(THREE, [PriceBar(FRIDAY - timedelta(days=1), Decimal("9.0000"))])

    assert await _oldest(factory) == FRIDAY_CLOSE - timedelta(days=1)


async def test_a_symbol_with_only_a_quote_counts_by_the_quote(
    factory: async_sessionmaker[AsyncSession],
):
    async with factory() as session, session.begin():
        await _register(session, ONE)
        await SqlQuoteStore(session).save_many({ONE: _quote(FRIDAY_CLOSE)})

    assert await _oldest(factory) == FRIDAY_CLOSE


async def test_a_close_in_summer_counts_as_1730_amsterdam_which_is_1530_utc(
    factory: async_sessionmaker[AsyncSession],
):
    async with factory() as session, session.begin():
        await _register(session, ONE)
        await SqlPriceStore(session).upsert(ONE, [PriceBar(date(2026, 7, 10), Decimal("9.0000"))])

    assert await _oldest(factory) == datetime(2026, 7, 10, 15, 30, tzinfo=UTC)


async def test_prices_of_a_symbol_that_is_not_registered_do_not_count(
    factory: async_sessionmaker[AsyncSession],
):
    async with factory() as session, session.begin():
        await _register(session, ONE)
        await SqlPriceStore(session).upsert(ONE, [PriceBar(FRIDAY, Decimal("9.0000"))])
        # An orphan: prices and a quote for an id with no Symbol, much older.
        await SqlPriceStore(session).upsert(TWO, [PriceBar(date(2020, 1, 3), Decimal("9.0000"))])
        await SqlQuoteStore(session).save_many({THREE: _quote(FRIDAY_CLOSE - timedelta(days=900))})

    assert await _oldest(factory) == FRIDAY_CLOSE


async def test_the_oldest_is_one_query_whatever_the_number_of_symbols(
    factory: async_sessionmaker[AsyncSession],
):
    async with factory() as session, session.begin():
        await _register(session, *(SymbolId(UUID(int=n)) for n in range(1, 8)))
        prices = SqlPriceStore(session)
        for n in range(1, 8):
            await prices.upsert(SymbolId(UUID(int=n)), [PriceBar(FRIDAY, Decimal("9.0000"))])

    async with factory() as session, session.begin():
        with query_budget() as seen:
            await SqlPriceReader(session).oldest_as_of()

    assert sum(seen.values()) == 1
