"""The quote store, price reader and settings repository on real Postgres."""

from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.marketdata.adapters.inbound.api import SqlMarketdataApi
from app.marketdata.adapters.outbound.prices import SqlPriceStore
from app.marketdata.adapters.outbound.quotes import SqlPriceReader, SqlQuoteStore
from app.marketdata.adapters.outbound.settings import SqlMarketDataSettingsRepository
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.quote import Quote
from app.marketdata.domain.settings import DEFAULT_SETTINGS, MarketDataSettings
from app.platform.clock import FixedClock
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from tests.marketdata.fakes import EUR
from tests.marketdata.test_symbol_store import _counting_statements  # pyright: ignore[reportPrivateUsage]
from tests.support.n_plus_one import query_budget

NOON = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)
ONE, TWO = SymbolId(UUID(int=1)), SymbolId(UUID(int=2))


@pytest.fixture
async def factory(
    marketdata_engine: AsyncEngine,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    yield async_sessionmaker(marketdata_engine, expire_on_commit=False)


def _quote(price: str, as_of: datetime = NOON) -> Quote:
    return Quote(Money(Decimal(price), EUR), as_of, as_of + timedelta(minutes=1))


async def _save(factory: async_sessionmaker[AsyncSession], quotes: dict[SymbolId, Quote]):
    async with factory() as session, session.begin():
        await SqlQuoteStore(session).save_many(quotes)


async def _close(factory: async_sessionmaker[AsyncSession], symbol_id: SymbolId, day: date, c: str):
    async with factory() as session, session.begin():
        await SqlPriceStore(session).upsert(symbol_id, [PriceBar(day, Decimal(c))])


async def test_a_quote_round_trips_at_four_decimal_places_and_a_second_save_replaces_it(
    factory: async_sessionmaker[AsyncSession],
):
    await _save(factory, {ONE: _quote("12.34565"), TWO: _quote("1.0000")})
    await _save(factory, {TWO: _quote("2.5000", NOON + timedelta(hours=1))})

    async with factory() as session, session.begin():
        found = await SqlQuoteStore(session).get_many([ONE, TWO, SymbolId(UUID(int=9))])

    assert set(found) == {ONE, TWO}
    assert found[ONE] == _quote("12.3456")  # ties round to the even neighbour
    assert found[TWO].price.amount == Decimal("2.5000")
    assert found[TWO].as_of == NOON + timedelta(hours=1)


async def test_get_many_and_save_many_are_one_statement_each(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    quotes = {SymbolId(UUID(int=n)): _quote("1.0000") for n in range(1, 30)}

    async with factory() as session, session.begin():
        with _counting_statements(marketdata_engine) as writes:
            await SqlQuoteStore(session).save_many(quotes)
        with _counting_statements(marketdata_engine) as reads:
            await SqlQuoteStore(session).get_many(list(quotes))

    assert len(writes) == 1
    assert len(reads) == 1


async def test_delete_drops_only_that_symbols_quote(factory: async_sessionmaker[AsyncSession]):
    await _save(factory, {ONE: _quote("1.0000"), TWO: _quote("2.0000")})

    async with factory() as session, session.begin():
        await SqlQuoteStore(session).delete(ONE)
        found = await SqlQuoteStore(session).get_many([ONE, TWO])

    assert set(found) == {TWO}


async def test_the_reader_gives_the_quote_and_the_last_close_of_each_symbol_in_one_query(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    await _save(factory, {ONE: _quote("5.0000")})
    await _close(factory, ONE, date(2026, 11, 20), "4.0000")
    await _close(factory, ONE, date(2026, 11, 23), "4.5000")
    await _close(factory, TWO, date(2026, 11, 23), "7.0000")
    unknown = SymbolId(UUID(int=99))

    async with factory() as session, session.begin():
        with _counting_statements(marketdata_engine) as statements, query_budget(threshold=1):
            readings = await SqlPriceReader(session).readings([ONE, TWO, unknown])

    assert len(statements) == 1
    assert set(readings) == {ONE, TWO}
    assert readings[ONE].quote == _quote("5.0000")
    assert readings[ONE].close == PriceBar(date(2026, 11, 23), Decimal("4.5000"))
    assert readings[TWO].quote is None
    assert readings[TWO].close == PriceBar(date(2026, 11, 23), Decimal("7.0000"))


async def test_a_symbol_with_only_a_quote_is_read_too(factory: async_sessionmaker[AsyncSession]):
    await _save(factory, {ONE: _quote("5.0000")})

    async with factory() as session, session.begin():
        readings = await SqlPriceReader(session).readings([ONE])

    assert readings[ONE].close is None


async def test_latest_prices_pick_the_newer_with_the_data_age_in_one_query_for_any_batch(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    await _save(factory, {ONE: _quote("5.0000", NOON - timedelta(hours=1))})
    await _close(factory, ONE, date(2026, 11, 20), "4.0000")
    await _close(factory, TWO, date(2026, 11, 23), "7.0000")
    api = SqlMarketdataApi(factory, FixedClock(NOON))
    others = [SymbolId(UUID(int=n)) for n in range(10, 40)]

    with _counting_statements(marketdata_engine) as statements, query_budget(threshold=1):
        latest = await api.latest_prices([ONE, TWO, *others])

    assert len(statements) == 1
    assert set(latest) == {ONE, TWO}
    assert (latest[ONE].source, latest[ONE].price.amount) == ("quote", Decimal("5.0000"))
    assert latest[ONE].data_age == timedelta(hours=1)
    assert (latest[TWO].source, latest[TWO].data_age) == ("close", timedelta(hours=19, minutes=30))
    assert await api.latest_prices([]) == {}


async def test_the_settings_default_until_saved_and_a_second_save_replaces_the_row(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    async with factory() as session, session.begin():
        assert await SqlMarketDataSettingsRepository(session).get() == DEFAULT_SETTINGS
    async with factory() as session, session.begin():
        await SqlMarketDataSettingsRepository(session).save(MarketDataSettings(60, time(7, 5)))
    async with factory() as session, session.begin():
        await SqlMarketDataSettingsRepository(session).save(MarketDataSettings(30, time(19, 0)))

    async with factory() as session, session.begin():
        assert await SqlMarketDataSettingsRepository(session).get() == MarketDataSettings(
            30, time(19, 0)
        )
