"""The daily price job on real Postgres: events with the run's writes, query budget, entry point."""

from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.marketdata.adapters.inbound.daily_job import build_update_daily_prices, run_daily_prices
from app.marketdata.adapters.outbound.job_runs import SqlJobRunRepository
from app.marketdata.adapters.outbound.symbols import SqlSymbolRepository
from app.marketdata.application.api import DailyPricesUpdated, PricesUpdated, PriceUpdateFailed
from app.marketdata.application.commands.backfill_price_history import InFlightBackfills
from app.marketdata.application.commands.update_daily_prices import UpdateDailyPrices
from app.marketdata.application.errors import ProviderError
from app.marketdata.domain.job_run import JOB_DAILY_PRICES, JobRun, JobRunStatus
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.symbol import BackfillState, Symbol
from app.platform.app_factory import create_app
from app.platform.clock import FixedClock
from app.platform.settings import Settings
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId
from tests.marketdata.fakes import EUR, FAKE_ISIN, FakeMarketDataProvider
from tests.support.n_plus_one import query_budget

# Wednesday 2026-11-25, 21:00 in Amsterdam.
AT = datetime(2026, 11, 25, 20, 0, tzinfo=UTC)
FRIDAY, MON, TUE, WED = (date(2026, 11, d) for d in (20, 23, 24, 25))


@pytest.fixture
async def factory(
    marketdata_engine: AsyncEngine,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    yield async_sessionmaker(marketdata_engine, expire_on_commit=False)


async def _seed(factory: async_sessionmaker[AsyncSession], count: int) -> list[str]:
    """`count` complete Symbols with a close on Friday and a succeeded run that day."""
    tickers: list[str] = []
    async with factory() as session, session.begin():
        for n in range(1, count + 1):
            ticker = f"FAKE{n}.DE"
            tickers.append(ticker)
            await _add(session, n, ticker)
        await session.execute(
            text(
                "INSERT INTO marketdata.price_daily (symbol_id, day, adjusted_close)"
                " SELECT id, :day, 40.0000 FROM marketdata.symbol"
            ),
            {"day": FRIDAY},
        )
        await SqlJobRunRepository(session).add(
            JobRun(UUID(int=900), JOB_DAILY_PRICES, FRIDAY, JobRunStatus.SUCCEEDED, AT, AT, 0, 0, 0)
        )
    return tickers


async def _add(session: AsyncSession, n: int, ticker: str) -> None:
    # The ticker differs per Symbol, so the (ISIN, exchange, ticker) key never repeats.
    await SqlSymbolRepository(session).add(
        Symbol(
            SymbolId(UUID(int=n)),
            ISIN(FAKE_ISIN),
            "XETR",
            ticker,
            f"Fund {n}",
            EUR,
            FRIDAY,
            BackfillState.COMPLETE,
            AT,
        )
    )


def _use_case(
    factory: async_sessionmaker[AsyncSession], provider: FakeMarketDataProvider
) -> UpdateDailyPrices:
    app = create_app(
        Settings(db_password="test", database_url="postgresql+asyncpg://x:y@127.0.0.1:1/none"),
        FixedClock(AT),
    )
    app.state.session_factory = factory
    return build_update_daily_prices(app, provider, InFlightBackfills())


async def test_a_run_commits_prices_job_run_and_events_together(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    tickers = await _seed(factory, 2)
    history = [PriceBar(d, Decimal("41.5000")) for d in (MON, TUE, WED)]
    provider = FakeMarketDataProvider(history=history)
    provider.fail_ticker(tickers[1], ProviderError("bad"))

    await _use_case(factory, provider)()

    async with marketdata_engine.connect() as conn:
        runs = (
            await conn.execute(
                text(
                    "SELECT trading_day, status, symbols_updated, symbols_failed, provider_calls"
                    " FROM marketdata.job_run WHERE id <> :seed ORDER BY trading_day"
                ),
                {"seed": UUID(int=900)},
            )
        ).all()
        events = (
            (await conn.execute(text("SELECT event_type FROM marketdata.outbox ORDER BY event_id")))
            .scalars()
            .all()
        )
        prices = (
            await conn.execute(text("SELECT count(*) FROM marketdata.price_daily"))
        ).scalar_one()
    assert [tuple(r) for r in runs] == [
        (MON, "succeeded", 1, 1, 2),
        (TUE, "succeeded", 1, 1, 0),
        (WED, "succeeded", 1, 1, 0),
    ]
    updated, daily, failed = (
        PricesUpdated.event_type,
        DailyPricesUpdated.event_type,
        PriceUpdateFailed.event_type,
    )
    # The failure is announced by the first day of the run only.
    assert list(events) == [updated, daily, failed, updated, daily, updated, daily]
    assert prices == 2 + 3

    async with factory() as session, session.begin():
        assert await SqlJobRunRepository(session).last_succeeded_day() == WED


async def test_a_failed_run_does_not_count_as_a_success(
    factory: async_sessionmaker[AsyncSession],
):
    async with factory() as session, session.begin():
        repo = SqlJobRunRepository(session)
        await repo.add(
            JobRun(UUID(int=1), JOB_DAILY_PRICES, MON, JobRunStatus.SUCCEEDED, AT, AT, 1, 0, 1)
        )
        await repo.add(
            JobRun(UUID(int=2), JOB_DAILY_PRICES, TUE, JobRunStatus.FAILED, AT, AT, 0, 1, 1)
        )
    async with factory() as session, session.begin():
        assert await SqlJobRunRepository(session).last_succeeded_day() == MON


async def test_job_run_reads_and_price_writes_use_a_constant_number_of_queries(
    factory: async_sessionmaker[AsyncSession],
):
    await _seed(factory, 12)
    provider = FakeMarketDataProvider(
        history=[PriceBar(d, Decimal("41.5000")) for d in (MON, TUE, WED)]
    )

    with query_budget():
        await _use_case(factory, provider)()

    assert len(provider.history_requests) == 12


async def test_the_entry_point_reports_an_unhandled_error_and_reraises(
    migrated_url: str, marketdata_engine: AsyncEngine
):
    class _Broken(FakeMarketDataProvider):
        async def daily_history(self, ticker: str, from_day: date) -> list[PriceBar]:
            raise RuntimeError("balance 1234.50")

    app = create_app(
        Settings(db_password="test", database_url=migrated_url, events_dispatcher_enabled=False),
        FixedClock(AT),
    )
    factory = async_sessionmaker(marketdata_engine, expire_on_commit=False)
    app.state.session_factory = factory
    app.state.error_reporter = _RecordingReporter()
    await _seed(factory, 1)

    with pytest.raises(RuntimeError):
        await run_daily_prices(app, _Broken(), InFlightBackfills())

    [(source, _reference)] = app.state.error_reporter.reports
    assert source == "marketdata.daily_prices"


class _RecordingReporter:
    def __init__(self) -> None:
        self.reports: list[tuple[str, str]] = []

    async def report(self, exc: BaseException, source: str, reference_id: str) -> None:
        self.reports.append((source, reference_id))


async def test_a_retried_failed_day_replaces_its_row_and_a_succeeded_day_is_never_replaced(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    async with factory() as session, session.begin():
        repo = SqlJobRunRepository(session)
        assert await repo.add(
            JobRun(UUID(int=1), JOB_DAILY_PRICES, MON, JobRunStatus.FAILED, AT, AT, 0, 1, 1)
        )
        assert await repo.add(
            JobRun(UUID(int=2), JOB_DAILY_PRICES, MON, JobRunStatus.SUCCEEDED, AT, AT, 1, 0, 1)
        )
        assert not await repo.add(
            JobRun(UUID(int=3), JOB_DAILY_PRICES, MON, JobRunStatus.SUCCEEDED, AT, AT, 5, 0, 5)
        )
        assert not await repo.add(
            JobRun(UUID(int=4), JOB_DAILY_PRICES, MON, JobRunStatus.FAILED, AT, AT, 0, 1, 1)
        )

    async with marketdata_engine.connect() as conn:
        rows = (
            await conn.execute(
                text("SELECT id, job, status, symbols_updated FROM marketdata.job_run")
            )
        ).all()
    assert [tuple(r) for r in rows] == [(UUID(int=2), "daily_prices", "succeeded", 1)]


async def test_a_day_that_succeeded_elsewhere_rolls_back_the_runs_writes_and_events(
    factory: async_sessionmaker[AsyncSession], marketdata_engine: AsyncEngine
):
    await _seed(factory, 1)
    provider = FakeMarketDataProvider(
        history=[PriceBar(d, Decimal("41.5000")) for d in (MON, TUE, WED)]
    )

    async def other_run_wins() -> None:
        async with factory() as session, session.begin():
            await SqlJobRunRepository(session).add(
                JobRun(
                    UUID(int=901), JOB_DAILY_PRICES, MON, JobRunStatus.SUCCEEDED, AT, AT, 1, 0, 1
                )
            )

    provider.set_during_history(other_run_wins)

    await _use_case(factory, provider)()

    async with marketdata_engine.connect() as conn:
        outbox = (await conn.execute(text("SELECT count(*) FROM marketdata.outbox"))).scalar_one()
        prices = (
            await conn.execute(text("SELECT count(*) FROM marketdata.price_daily"))
        ).scalar_one()
    assert outbox == 0 and prices == 1
