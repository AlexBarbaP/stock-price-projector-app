"""The start-up re-fetch of Quoted closes on real Postgres (ADR 0055), through its entry point."""

from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.marketdata.adapters.inbound.api import SqlMarketdataApi
from app.marketdata.adapters.inbound.daily_job import run_daily_prices
from app.marketdata.adapters.inbound.quoted_close_fill import run_quoted_close_fill
from app.marketdata.adapters.outbound.symbols import SqlSymbolRepository
from app.marketdata.application.api import FailureReason, PricesUpdated, PriceUpdateFailed
from app.marketdata.application.commands.backfill_price_history import InFlightBackfills
from app.marketdata.application.errors import ProviderError
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.symbol import BackfillState, Symbol
from app.platform.app_factory import create_app
from app.platform.clock import FixedClock
from app.platform.settings import Settings
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId
from tests.marketdata.fakes import EUR, FAKE_ISIN, FakeMarketDataProvider
from tests.support.n_plus_one import query_budget

# Wednesday 2026-11-25, 21:00 in Amsterdam.
AT = datetime(2026, 11, 25, 20, 0, tzinfo=UTC)
MON, TUE = date(2026, 11, 23), date(2026, 11, 24)
EVER = DateRange(date(1970, 1, 1), date(2100, 1, 1))
FILLED, BARE = SymbolId(UUID(int=1)), SymbolId(UUID(int=2))
# What the provider now answers: both closes for each day.
HISTORY = [
    PriceBar(MON, Decimal("40.0000"), Decimal("41.0000")),
    PriceBar(TUE, Decimal("40.5000"), Decimal("41.5000")),
]


@pytest.fixture
async def factory(
    marketdata_engine: AsyncEngine,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    yield async_sessionmaker(marketdata_engine, expire_on_commit=False)


def _app(factory: async_sessionmaker[AsyncSession]) -> FastAPI:
    app = create_app(
        Settings(db_password="test", database_url="postgresql+asyncpg://x:y@127.0.0.1:1/none"),
        FixedClock(AT),
    )
    app.state.session_factory = factory
    return app


async def _seed(factory: async_sessionmaker[AsyncSession]) -> None:
    """Two complete Symbols stored before the upgrade: FILLED already has its Quoted closes,
    BARE has only Adjusted closes."""
    async with factory() as session, session.begin():
        for n, symbol_id in enumerate((FILLED, BARE), start=1):
            await SqlSymbolRepository(session).add(
                Symbol(symbol_id, ISIN(FAKE_ISIN), "XETR", f"FAKE{n}.DE", f"Fund {n}", EUR,
                       MON, BackfillState.COMPLETE, AT)
            )  # fmt: skip
        await session.execute(
            text(
                "INSERT INTO marketdata.price_daily (symbol_id, day, adjusted_close, quoted_close)"
                " VALUES (:filled, :mon, 39.0000, 41.0000), (:filled, :tue, 39.5000, 41.5000),"
                " (:bare, :mon, 39.0000, NULL), (:bare, :tue, 39.5000, NULL)"
            ),
            {"filled": FILLED.value, "bare": BARE.value, "mon": MON, "tue": TUE},
        )


async def _outbox(engine: AsyncEngine) -> list[str]:
    async with engine.connect() as conn:
        rows = await conn.execute(text("SELECT event_type FROM marketdata.outbox"))
        return [str(r) for r in rows.scalars()]


async def _state(engine: AsyncEngine, symbol_id: SymbolId) -> str:
    async with engine.connect() as conn:
        row = await conn.execute(
            text("SELECT backfill_state FROM marketdata.symbol WHERE id = :id"),
            {"id": symbol_id.value},
        )
        return str(row.scalar_one())


async def test_a_symbol_with_only_adjusted_closes_gets_quoted_closes_and_a_rerun_changes_nothing(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    await _seed(factory)
    provider = FakeMarketDataProvider(history=HISTORY)
    app = _app(factory)
    api = SqlMarketdataApi(factory, FixedClock(AT))

    with query_budget():
        await run_quoted_close_fill(app, provider, InFlightBackfills())
    after_first = await api.quoted_close_series_batch([FILLED, BARE], EVER)
    events_after_first = await _outbox(marketdata_engine)
    await run_quoted_close_fill(app, provider, InFlightBackfills())

    assert provider.history_requests == [("FAKE2.DE", date(1970, 1, 1))]
    assert [(p.day, p.close) for p in after_first[BARE].points] == [
        (MON, Decimal("41.0000")),
        (TUE, Decimal("41.5000")),
    ]
    assert await _state(marketdata_engine, BARE) == "complete"
    assert events_after_first == [PricesUpdated.event_type]
    assert await _outbox(marketdata_engine) == events_after_first
    assert await api.quoted_close_series_batch([FILLED, BARE], EVER) == after_first


async def test_a_failed_re_fetch_is_reported_like_a_failed_backfill(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    await _seed(factory)
    provider = FakeMarketDataProvider(history=HISTORY, history_error=ProviderError("bad"))

    await run_quoted_close_fill(_app(factory), provider, InFlightBackfills())

    assert await _state(marketdata_engine, BARE) == "failed"
    assert await _state(marketdata_engine, FILLED) == "complete"
    async with marketdata_engine.connect() as conn:
        payload = (
            await conn.execute(
                text("SELECT payload FROM marketdata.outbox WHERE event_type = :t"),
                {"t": PriceUpdateFailed.event_type},
            )
        ).scalar_one()
    assert payload["scope"] == "backfill"
    assert payload["symbol_ids"] == [str(BARE.value)]
    assert payload["reason"] == FailureReason.PROVIDER_ERROR.value


async def _insert_row(
    factory: async_sessionmaker[AsyncSession], symbol_id: SymbolId, day: date
) -> None:
    async with factory() as session, session.begin():
        await session.execute(
            text(
                "INSERT INTO marketdata.price_daily (symbol_id, day, adjusted_close, quoted_close)"
                " VALUES (:id, :day, 39.0000, NULL)"
            ),
            {"id": symbol_id.value, "day": day},
        )


async def test_a_stored_day_the_provider_no_longer_returns_is_fetched_once_only(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    await _seed(factory)
    await _insert_row(factory, BARE, date(2026, 11, 20))  # the provider's history starts on MON
    provider = FakeMarketDataProvider(history=HISTORY)

    await run_quoted_close_fill(_app(factory), provider, InFlightBackfills())
    events = await _outbox(marketdata_engine)
    await run_quoted_close_fill(_app(factory), provider, InFlightBackfills())

    assert provider.history_requests == [("FAKE2.DE", date(1970, 1, 1))]
    assert await _state(marketdata_engine, BARE) == "complete"
    assert await _outbox(marketdata_engine) == events == [PricesUpdated.event_type]


async def test_a_delisted_symbol_stays_complete_and_is_asked_once_across_start_and_daily_run(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    await _seed(factory)
    provider = FakeMarketDataProvider(history=[])
    app = _app(factory)

    for _ in range(2):  # two starts: the fill, then the daily run whose resume retries
        await run_quoted_close_fill(app, provider, InFlightBackfills())
        await run_daily_prices(app, provider, InFlightBackfills())

    full_history = [r for r in provider.history_requests if r == ("FAKE2.DE", date(1970, 1, 1))]
    assert len(full_history) == 1
    assert await _state(marketdata_engine, BARE) == "complete"
    assert PriceUpdateFailed.event_type not in await _outbox(marketdata_engine)


async def test_a_day_stored_after_the_attempt_without_a_quoted_close_is_filled(
    factory: async_sessionmaker[AsyncSession],
):
    await _seed(factory)
    provider = FakeMarketDataProvider(history=HISTORY)
    await run_quoted_close_fill(_app(factory), provider, InFlightBackfills())
    await _insert_row(factory, BARE, date(2026, 11, 26))

    await run_quoted_close_fill(_app(factory), provider, InFlightBackfills())

    assert len(provider.history_requests) == 2


async def test_a_day_the_provider_had_not_published_at_the_attempt_is_filled_later(
    factory: async_sessionmaker[AsyncSession],
):
    """The provider's newest bar is TUE while WED is already due: WED, stored later without a
    Quoted close, must still be filled at the next start."""
    await _seed(factory)
    provider = FakeMarketDataProvider(history=HISTORY)
    await run_quoted_close_fill(_app(factory), provider, InFlightBackfills())
    await _insert_row(factory, BARE, date(2026, 11, 25))

    await run_quoted_close_fill(_app(factory), provider, InFlightBackfills())

    assert len(provider.history_requests) == 2
