"""The price store and the published series on real Postgres, plus the upsert property."""

from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.marketdata.adapters.inbound.api import SqlMarketdataApi
from app.marketdata.adapters.outbound.prices import SqlPriceStore
from app.marketdata.application.api import PriceHistoryStamp
from app.marketdata.domain.price import PriceBar
from app.platform.clock import FixedClock
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.symbol_id import SymbolId
from tests.marketdata.test_symbol_store import _counting_statements  # pyright: ignore[reportPrivateUsage]
from tests.support.n_plus_one import query_budget

ONE, TWO = SymbolId(UUID(int=1)), SymbolId(UUID(int=2))
DAY = date(2026, 11, 2)
DAY_NOON = datetime(2026, 11, 2, 12, 0, tzinfo=UTC)
EVER = DateRange(date(1970, 1, 1), date(2100, 1, 1))


@pytest.fixture
async def factory(
    marketdata_engine: AsyncEngine,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    yield async_sessionmaker(marketdata_engine, expire_on_commit=False)


async def _store(factory: async_sessionmaker[AsyncSession], symbol_id: SymbolId, *bars: PriceBar):
    async with factory() as session, session.begin():
        await SqlPriceStore(session).upsert(symbol_id, bars)


async def _read(factory: async_sessionmaker[AsyncSession], symbol_id: SymbolId) -> list[PriceBar]:
    async with factory() as session, session.begin():
        return list((await SqlPriceStore(session).series([symbol_id], EVER)).get(symbol_id, []))


async def test_prices_round_trip_at_four_decimal_places(
    factory: async_sessionmaker[AsyncSession],
):
    await _store(factory, ONE, PriceBar(DAY, Decimal("123.4567")))

    assert await _read(factory, ONE) == [PriceBar(DAY, Decimal("123.4567"))]


@pytest.mark.parametrize(
    ("given", "stored"),
    [
        ("1.00005", "1.0000"),  # tie rounds to the even neighbour (down)
        ("1.00015", "1.0002"),  # tie rounds to the even neighbour (up)
        ("1.00006", "1.0001"),
    ],
)
async def test_prices_beyond_four_decimal_places_round_half_even(
    factory: async_sessionmaker[AsyncSession], given: str, stored: str
):
    await _store(factory, ONE, PriceBar(DAY, Decimal(given)))

    assert await _read(factory, ONE) == [PriceBar(DAY, Decimal(stored))]


async def test_the_series_is_sorted_by_day_whatever_the_insertion_order(
    factory: async_sessionmaker[AsyncSession],
):
    days = [DAY + timedelta(i) for i in (5, 1, 9, 3, 0, 7)]
    for day in days:
        await _store(factory, ONE, PriceBar(day, Decimal("1.0000")))

    assert [bar.day for bar in await _read(factory, ONE)] == sorted(days)


async def test_a_repeated_day_replaces_its_close(factory: async_sessionmaker[AsyncSession]):
    await _store(factory, ONE, PriceBar(DAY, Decimal("1.0000")))
    await _store(factory, ONE, PriceBar(DAY, Decimal("2.0000")), PriceBar(DAY, Decimal("3.0000")))

    assert await _read(factory, ONE) == [PriceBar(DAY, Decimal("3.0000"))]


async def test_range_reads_use_the_primary_key(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    await _store(factory, ONE, *(PriceBar(DAY + timedelta(i), Decimal(i)) for i in range(50)))
    async with marketdata_engine.begin() as conn:
        await conn.execute(text("SET LOCAL enable_seqscan = off"))
        plan = "\n".join(
            row[0]
            for row in await conn.execute(
                text(
                    "EXPLAIN SELECT day, adjusted_close FROM marketdata.price_daily"
                    " WHERE symbol_id = :id AND day BETWEEN :a AND :b ORDER BY day"
                ),
                {"id": ONE.value, "a": DAY, "b": DAY + timedelta(10)},
            )
        )

    assert "price_daily_pkey" in plan


async def test_the_series_of_one_symbol_is_one_query_and_the_batch_is_one_query_too(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    await _store(
        factory,
        ONE,
        PriceBar(DAY, Decimal("1.5000")),
        PriceBar(DAY + timedelta(1), Decimal("2.5000")),
    )
    await _store(factory, TWO, PriceBar(DAY, Decimal("9.0000")))
    api = SqlMarketdataApi(factory, FixedClock(DAY_NOON))
    unknown = SymbolId(UUID(int=99))

    with _counting_statements(marketdata_engine) as single_statements:
        single = await api.adjusted_close_series(ONE, EVER)
    with _counting_statements(marketdata_engine) as batch_statements, query_budget(threshold=1):
        batch = await api.adjusted_close_series_batch([ONE, TWO, unknown], EVER)

    assert len(single_statements) == 1
    assert len(batch_statements) == 1
    assert [(p.day, p.close) for p in single.points] == [
        (DAY, Decimal("1.5000")),
        (DAY + timedelta(1), Decimal("2.5000")),
    ]
    assert single.currency.code == "EUR"
    assert set(batch) == {ONE, TWO, unknown}
    assert len(batch[TWO].points) == 1 and batch[unknown].points == []


async def test_delete_all_drops_only_that_symbols_prices(
    factory: async_sessionmaker[AsyncSession],
):
    await _store(factory, ONE, PriceBar(DAY, Decimal("1.0000")))
    await _store(factory, TWO, PriceBar(DAY, Decimal("2.0000")))

    async with factory() as session, session.begin():
        await SqlPriceStore(session).delete_all(ONE)

    assert await _read(factory, ONE) == []
    assert len(await _read(factory, TWO)) == 1


_bars = st.lists(
    st.builds(
        PriceBar,
        st.dates(min_value=date(2000, 1, 1), max_value=date(2000, 3, 1)),
        st.decimals(min_value=0, max_value=1000, places=4),
    ),
    max_size=30,
)


@settings(
    max_examples=25, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture]
)
@given(batches=st.lists(_bars, min_size=1, max_size=4))
async def test_after_any_sequence_of_upserts_there_is_one_row_per_date_sorted(
    batches: list[list[PriceBar]], factory: async_sessionmaker[AsyncSession]
):
    async with factory() as session, session.begin():
        await SqlPriceStore(session).delete_all(ONE)
    expected: dict[date, Decimal] = {}
    for batch in batches:
        await _store(factory, ONE, *batch)
        expected.update({bar.day: bar.adjusted_close for bar in batch})

    stored = await _read(factory, ONE)

    assert [bar.day for bar in stored] == sorted(expected)
    assert {bar.day: bar.adjusted_close for bar in stored} == expected


async def test_price_history_stamps_are_one_cheap_query_with_first_last_and_count(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    await _store(
        factory,
        ONE,
        PriceBar(DAY, Decimal("1.5000")),
        PriceBar(DAY + timedelta(3), Decimal("2.5000")),
        PriceBar(DAY + timedelta(1), Decimal("2.0000")),
    )
    await _store(factory, TWO, PriceBar(DAY, Decimal("9.0000")))
    api = SqlMarketdataApi(factory, FixedClock(DAY_NOON))
    unknown = SymbolId(UUID(int=99))

    with _counting_statements(marketdata_engine) as statements, query_budget(threshold=1):
        stamps = await api.price_history_stamps([ONE, TWO, unknown])

    assert len(statements) == 1
    assert stamps == {
        ONE: PriceHistoryStamp(ONE, DAY, DAY + timedelta(3), 3),
        TWO: PriceHistoryStamp(TWO, DAY, DAY, 1),
    }
    assert await api.price_history_stamps([]) == {}


async def test_a_backfill_changes_the_stamp_without_a_new_last_day(
    factory: async_sessionmaker[AsyncSession],
):
    await _store(factory, ONE, PriceBar(DAY, Decimal("1.5000")))
    api = SqlMarketdataApi(factory, FixedClock(DAY_NOON))
    before = await api.price_history_stamps([ONE])

    await _store(factory, ONE, PriceBar(DAY - timedelta(30), Decimal("1.0000")))

    assert (await api.price_history_stamps([ONE])) != before


async def test_the_quoted_close_series_holds_only_the_days_with_a_quoted_close(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    await _store(
        factory,
        ONE,
        PriceBar(DAY, Decimal("1.5000"), Decimal("1.6000")),
        PriceBar(DAY + timedelta(1), Decimal("2.5000")),
        PriceBar(DAY + timedelta(2), Decimal("3.5000"), Decimal("3.712345")),
    )
    await _store(factory, TWO, PriceBar(DAY, Decimal("9.0000")))
    api = SqlMarketdataApi(factory, FixedClock(DAY_NOON))
    unknown = SymbolId(UUID(int=99))

    single = await api.quoted_close_series(ONE, EVER)
    with _counting_statements(marketdata_engine) as statements, query_budget(threshold=1):
        batch = await api.quoted_close_series_batch([ONE, TWO, unknown], EVER)

    assert [(p.day, p.close) for p in single.points] == [
        (DAY, Decimal("1.6000")),
        (DAY + timedelta(2), Decimal("3.7123")),
    ]
    assert single.currency.code == "EUR"
    assert len(statements) == 1
    assert batch[ONE] == single
    assert batch[TWO].points == [] and batch[unknown].points == []
    adjusted = await api.adjusted_close_series(ONE, EVER)
    assert [p.close for p in adjusted.points] == [
        Decimal("1.5000"),
        Decimal("2.5000"),
        Decimal("3.5000"),
    ]


async def test_writing_a_day_again_sets_both_closes_and_never_erases_a_quoted_close(
    factory: async_sessionmaker[AsyncSession],
):
    await _store(factory, ONE, PriceBar(DAY, Decimal("1.0000")))
    await _store(factory, ONE, PriceBar(DAY, Decimal("2.0000"), Decimal("2.2000")))
    filled = await _read(factory, ONE)
    await _store(factory, ONE, PriceBar(DAY, Decimal("3.0000")))

    assert filled == [PriceBar(DAY, Decimal("2.0000"), Decimal("2.2000"))]
    assert await _read(factory, ONE) == [PriceBar(DAY, Decimal("3.0000"), Decimal("2.2000"))]
