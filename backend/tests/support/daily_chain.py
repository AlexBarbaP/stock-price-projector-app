"""Test harness for the daily chain (spec 12): the daily price job, then the event dispatcher.

`DailyChain` runs spec 03's `UpdateDailyPrices` with the fake provider and a fixed Clock against
the migrated database, then drains spec 02's dispatcher (`run_once` until no work is left). It
records every `DailyPricesUpdated` the dispatcher delivered, in delivery order, and takes extra
subscriptions so later tickets of spec 12 can add their own handlers. Use the `daily_chain`
fixture.
"""

from collections.abc import AsyncGenerator, AsyncIterator, Sequence
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.marketdata.adapters.inbound.daily_job import run_daily_prices
from app.marketdata.adapters.outbound.job_runs import SqlJobRunRepository
from app.marketdata.application.api import DailyPricesUpdated
from app.marketdata.application.commands.backfill_price_history import InFlightBackfills
from app.marketdata.domain.job_run import JOB_DAILY_PRICES, JobRun, JobRunStatus
from app.marketdata.domain.price import PriceBar
from app.platform.app_factory import collected_event_publishers, create_app
from app.platform.clock import FixedClock
from app.platform.events.dispatcher import Dispatcher
from app.platform.settings import Settings
from app.ports.events import HandlerContext, Subscription, subscribe
from app.shared_kernel.symbol_id import SymbolId
from tests.marketdata.fakes import FakeMarketDataProvider
from tests.support.events import truncate_event_tables
from tests.support.n_plus_one import query_budget

# Wednesday 2026-11-25, 21:00 in Amsterdam: the 18:30 job time has passed.
WEDNESDAY_EVENING = datetime(2026, 11, 25, 20, 0, tzinfo=UTC)
FRIDAY, MON, TUE, WED = (date(2026, 11, d) for d in (20, 23, 24, 25))
SEEDED_RUN = UUID(int=900)
_ISIN = "ZZTEST000004"


def weekday_bars(first: date, last: date, close: str = "41.5000") -> list[PriceBar]:
    """One bar for each weekday from `first` to `last`, what the fake provider returns."""
    bars: list[PriceBar] = []
    day = first
    while day <= last:
        if day.weekday() < 5:
            bars.append(PriceBar(day, Decimal(close)))
        day += timedelta(days=1)
    return bars


class StatementLog:
    """Every statement the engines run, for asserting how many queries a call makes."""

    def __init__(self, *engines: AsyncEngine) -> None:
        self.statements: list[str] = []
        for engine in engines:
            event.listen(engine.sync_engine, "before_cursor_execute", self._record)

    def _record(self, _c: Any, _cur: Any, statement: str, *_a: Any) -> None:
        self.statements.append(statement.lower())

    def count(self, fragment: str) -> int:
        return sum(fragment in s for s in self.statements)


class DailyChain:
    def __init__(self, app: Any, engine: AsyncEngine, clock: FixedClock) -> None:
        self.app = app
        self.engine = engine
        self.clock = clock
        self.provider = FakeMarketDataProvider()
        self.received: list[DailyPricesUpdated] = []
        self.extra_subscriptions: list[Subscription[Any]] = []

    @property
    def marketdata(self) -> Any:
        return self.app.state.marketdata_api

    async def seed_symbols(
        self, count: int, *, last_run_day: date | None = FRIDAY, first: int = 1
    ) -> list[SymbolId]:
        """`count` complete EUR Symbols. With `last_run_day`, each has a close that day and a
        succeeded run is recorded for it, so the next run catches up from the day after."""
        ids = [
            await self._add_symbol(SymbolId(UUID(int=0x2000 + n)))
            for n in range(first, first + count)
        ]
        if last_run_day is not None:
            async with self.engine.begin() as conn:
                await conn.execute(
                    text(
                        "INSERT INTO marketdata.price_daily (symbol_id, day, adjusted_close)"
                        " SELECT id, :day, 40.0000 FROM marketdata.symbol"
                        " ON CONFLICT DO NOTHING"
                    ),
                    {"day": last_run_day},
                )
            await self.record_run(last_run_day)
        return ids

    async def record_run(self, day: date) -> None:
        """A succeeded daily run for `day`: the next job run catches up from the day after."""
        async with self.app.state.session_factory() as session, session.begin():
            await SqlJobRunRepository(session).add(
                JobRun(
                    SEEDED_RUN,
                    JOB_DAILY_PRICES,
                    day,
                    JobRunStatus.SUCCEEDED,
                    WEDNESDAY_EVENING,
                    WEDNESDAY_EVENING,
                    0,
                    0,
                    0,
                )
            )

    async def _add_symbol(self, symbol_id: SymbolId) -> SymbolId:
        """A complete EUR Symbol straight into marketdata's table (test side)."""
        async with self.engine.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO marketdata.symbol (id, isin, exchange, ticker, name, currency,"
                    " backfill_state) VALUES (:id, :isin, 'XETR', :ticker, 'Fake World Fund',"
                    " 'EUR', 'complete')"
                ),
                {"id": symbol_id.value, "isin": _ISIN, "ticker": f"FAKE{symbol_id.value.int}.DE"},
            )
        return symbol_id

    def provider_history(self, first: date, last: date, close: str = "41.5000") -> None:
        self.provider = FakeMarketDataProvider(history=weekday_bars(first, last, close))

    async def run_job(self, at: datetime = WEDNESDAY_EVENING) -> None:
        """One daily job run (with catch-up) at `at`, then the dispatcher drained."""
        self.clock.advance(at - self.clock.now())
        await run_daily_prices(self.app, self.provider, InFlightBackfills())
        await self.drain()

    async def drain(self) -> None:
        """Dispatcher passes until no work is left, each under its own N+1 budget (a pass polls
        every outbox once per publisher; a chain is several passes deep)."""
        dispatcher = self.dispatcher()
        while True:
            with query_budget():
                if not (await dispatcher.run_once()).work_done:
                    return

    def dispatcher(self) -> Dispatcher:
        async def record(event: DailyPricesUpdated, _ctx: HandlerContext) -> None:
            self.received.append(event)

        recorder = subscribe(
            DailyPricesUpdated,
            "notifications.daily_chain_recorder",
            "notifications",
            record,
        )
        return Dispatcher(
            self.app.state.session_factory,
            self.clock,
            Settings(db_password="test"),
            collected_event_publishers(),
            [recorder, *self.extra_subscriptions],
        )

    def with_subscriptions(self, subscriptions: Sequence[Subscription[Any]]) -> None:
        self.extra_subscriptions.extend(subscriptions)

    def statements(self) -> StatementLog:
        return StatementLog(self.engine, self.app.state.engine)


_TRUNCATE = (
    "TRUNCATE marketdata.symbol, marketdata.price_daily,"
    " marketdata.quoted_fill_attempt, marketdata.job_run,"
    " marketdata.quote, marketdata.market_data_settings, marketdata.request_budget,"
    " notifications.notification, valuation.label_board, valuation.label_announcement,"
    " valuation.projection_cache, valuation.valuation_settings, withdrawal.withdrawal_year,"
    " withdrawal.plan_snapshot, withdrawal.lifetime_snapshot, withdrawal.plan_month_announcement"
    " CASCADE"
)


async def _reset(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(text(_TRUNCATE))
        # Every module's outbox, deliveries and inbox, not only the chain's own: the drain
        # delivers any event left behind, and a portfolio test's TransactionsChanged gave the
        # plan-month alert an extra `transactions-changed` snapshot. The failing order is in the
        # docstring of test_an_event_an_earlier_test_left_in_another_modules_outbox_is_not_delivered
        # (tests/daily_chain/test_plan_month_alert.py).
        await truncate_event_tables(conn)
        # The one settings row survives a truncate; a test that changed it must not leak (the
        # withdrawal settings tests leave overpriced = 3, and the plan-month alert then said
        # EUR 12,000.00, not 9,000.00). Reproduce by removing this UPDATE and the reset in the
        # teardown of `engine` in tests/withdrawal/conftest.py, then run, in this order:
        # uv run pytest -p no:randomly tests/withdrawal/test_withdrawal_inputs_api.py
        #   tests/daily_chain/test_plan_month_alert.py
        await conn.execute(
            text(
                "UPDATE withdrawal.withdrawal_settings"
                " SET overpriced = 1.50, on_price = 0.75, underpriced = 0.00"
            )
        )


@asynccontextmanager
async def open_daily_chain(migrated_url: str) -> AsyncGenerator[DailyChain]:
    """The `daily_chain` fixture as a context manager, for a test that must change the database
    before the chain starts (e.g. to leave behind what an earlier test may leave)."""
    clock = FixedClock(WEDNESDAY_EVENING)
    engine = create_async_engine(migrated_url)
    await _reset(engine)
    app = create_app(Settings(db_password="test", database_url=migrated_url), clock)
    try:
        yield DailyChain(app, engine, clock)
    finally:
        await _reset(engine)
        await engine.dispose()
        await app.state.engine.dispose()


@pytest.fixture
async def daily_chain(migrated_url: str) -> AsyncIterator[DailyChain]:
    async with open_daily_chain(migrated_url) as chain:
        yield chain
