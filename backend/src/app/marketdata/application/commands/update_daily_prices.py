"""Command: the daily price update, with catch-up for missed trading days.

Steps, each its own transaction (ADR 0027: no provider call inside an open transaction):
resume unfinished backfills (each is one provider call, counted in the run); read what is due;
fetch history from the provider (once, for the first due day: one request per Symbol from its
last stored day + 1, none for a Symbol already current, none for a Symbol whose backfill is not
complete: it is not part of the run); then one transaction per due trading day, oldest first,
that stores the prices (first day only), writes the day's `job_run` and publishes its events. A
day that succeeded is never run again; a failed day stops the catch-up and is retried at the next
start. A fetch failure is announced by the first day of a run only, not for each catch-up day.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from uuid import UUID

import structlog

from app.marketdata.application.api import (
    DailyPricesUpdated,
    FailureReason,
    PricesUpdated,
    PriceUpdateFailed,
)
from app.marketdata.application.commands.backfill_price_history import (
    EARLIEST_HISTORY_DAY,
    REASON_PROVIDER_ERROR,
    BackfillPriceHistory,
    unavailable_reason,
)
from app.marketdata.application.errors import ProviderError, ProviderUnavailableError
from app.marketdata.application.ports.outbound.daily_price_units import (
    DailyPriceScope,
    DailyPriceUnits,
)
from app.marketdata.application.ports.outbound.market_data_provider import MarketDataProvider
from app.marketdata.application.queries.views import SymbolView
from app.marketdata.domain.job_run import JOB_DAILY_PRICES, JobRun, JobRunStatus
from app.marketdata.domain.price import PriceBar, bars_through
from app.marketdata.domain.symbol import BackfillState
from app.marketdata.domain.trading_calendar import TradingCalendar
from app.ports.events import DomainEvent
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.symbol_id import SymbolId

log = structlog.get_logger("daily_prices")

_COMPLETE = BackfillState.COMPLETE


class _Fetched:
    """What the provider returned (or failed to) for the Symbols that were due a request."""

    def __init__(self) -> None:
        self.bars: dict[SymbolId, list[PriceBar]] = {}
        self.failures: dict[SymbolId, FailureReason] = {}
        self.unavailable: FailureReason | None = None
        self.calls = 0

    @property
    def reason(self) -> FailureReason:
        return self.unavailable or REASON_PROVIDER_ERROR


class _DayAlreadySucceededError(Exception):
    """Raised inside a day's scope to roll it back."""


@dataclass(frozen=True, slots=True)
class _Plan:
    symbols: list[SymbolId]
    fetched: _Fetched
    removed: set[SymbolId]
    """Symbols that disappeared during the fetch; filled by the first day."""
    last_days: dict[SymbolId, date]
    """Each Symbol's newest stored day before the fetch."""
    fetch_started_at: datetime
    """The first day's run includes the provider fetch in its duration."""


@dataclass(frozen=True, slots=True)
class _Day:
    day: date
    is_latest: bool
    first: bool
    """The first day of a catch-up stores the fetched bars and counts the provider calls."""


class UpdateDailyPrices:
    def __init__(
        self,
        provider: MarketDataProvider,
        units: DailyPriceUnits,
        backfill: BackfillPriceHistory,
        clock: Clock,
        ids: IdGenerator,
        calendar: TradingCalendar,
    ) -> None:
        self._provider = provider
        self._units = units
        self._backfill = backfill
        self._clock = clock
        self._ids = ids
        self._calendar = calendar

    async def __call__(self) -> None:
        resumed_calls = await self._resume_backfills()
        async with self._units.begin() as scope:
            settings = await scope.settings.get()
            after = await scope.job_runs.last_succeeded_day()
            # A Symbol still not complete (its backfill failed, or another one is running) gets
            # its history from the backfill, never from this run's fetch.
            views = [v for v in await self._views(scope) if v.backfill_state is _COMPLETE]
            symbols = [SymbolId(v.id) for v in views]
            last_days = dict(await scope.prices.last_days(symbols))
        due = self._calendar.due_trading_days(self._clock.now(), settings.job_time, after)
        if not due:
            return
        fetch_started_at = self._clock.now()
        fetched = await self._fetch(views, last_days, due[-1])
        fetched.calls += resumed_calls
        plan = _Plan(symbols, fetched, set(), last_days, fetch_started_at)
        for index, day in enumerate(due):
            step = _Day(day, index == len(due) - 1, index == 0)
            if not await self._run_day(step, plan):
                return

    @staticmethod
    async def _views(scope: DailyPriceScope) -> list[SymbolView]:
        views = await scope.symbols.views(await scope.symbols.all_ids())
        return list(views.values())

    async def _resume_backfills(self) -> int:
        """Backfill every Symbol that is not complete; the provider calls made."""
        async with self._units.begin() as scope:
            views = await self._views(scope)
        calls = 0
        for view in views:
            if view.backfill_state is not _COMPLETE:
                calls += await self._backfill(SymbolId(view.id))
        return calls

    async def _fetch(
        self, views: list[SymbolView], last_days: dict[SymbolId, date], newest_due: date
    ) -> _Fetched:
        fetched = _Fetched()
        for view in views:
            symbol_id = SymbolId(view.id)
            last = last_days.get(symbol_id)
            if last is not None and last >= newest_due:
                continue
            if fetched.unavailable:
                fetched.failures[symbol_id] = fetched.unavailable
                continue
            from_day = EARLIEST_HISTORY_DAY if last is None else last + timedelta(days=1)
            fetched.calls += 1
            try:
                history = await self._provider.daily_history(view.ticker, from_day)
                # Never store a bar for a day that is not due yet: it may be unfinished.
                fetched.bars[symbol_id] = bars_through(history, newest_due)
            except ProviderUnavailableError as e:
                fetched.unavailable = unavailable_reason(e)
                fetched.failures[symbol_id] = fetched.unavailable
                # The refusal reason (budget, breaker) is logged and carried by the event.
                log.warning(
                    "daily_prices_provider_unavailable", refusal=e.reason and e.reason.value
                )
            except ProviderError:
                fetched.failures[symbol_id] = REASON_PROVIDER_ERROR
        return fetched

    async def _run_day(self, step: _Day, plan: _Plan) -> bool:
        """One trading day in one transaction; True when the run succeeded."""
        started_at = plan.fetch_started_at if step.first else self._clock.now()
        job_run_id = self._ids.new_id()
        failures = plan.fetched.failures
        calls = plan.fetched.calls if step.first else 0
        try:
            async with self._units.begin() as scope:
                if step.first:
                    # A Symbol removed during the fetch gets no rows and no events (ADR 0027).
                    present = set(await scope.symbols.all_ids())
                    plan.removed.update(s for s in plan.symbols if s not in present)
                    bars = {s: b for s, b in plan.fetched.bars.items() if s in present}
                    if bars:
                        await scope.prices.upsert_many(bars)
                symbols = [s for s in plan.symbols if s not in plan.removed]
                healthy = [s for s in symbols if s not in failures]
                stored = await scope.prices.series(healthy, DateRange(step.day, step.day))
                updated = [s for s in healthy if s in stored]
                failed = [s for s in symbols if s in failures]
                all_failed = bool(symbols) and len(failed) == len(symbols)
                status = JobRunStatus.FAILED if all_failed else JobRunStatus.SUCCEEDED
                run = JobRun(
                    job_run_id,
                    JOB_DAILY_PRICES,
                    step.day,
                    status,
                    started_at,
                    self._clock.now(),
                    len(updated),
                    len(failed),
                    calls,
                )
                if not await scope.job_runs.add(run):
                    raise _DayAlreadySucceededError(step.day)
                await self._publish(scope, step, job_run_id, status, updated, failed, plan)
        except _DayAlreadySucceededError:
            # Another run finished this day first: nothing of ours is committed or published.
            log.info("daily_prices_day_already_succeeded", trading_day=step.day.isoformat())
            return False
        duration = self._clock.now() - started_at
        log.info(
            "daily_prices_run",
            trading_day=step.day.isoformat(),
            status=status.value,
            job_run_id=str(job_run_id),
            duration_ms=int(duration.total_seconds() * 1000),
            symbols_updated=len(updated),
            symbols_failed=len(failed),
            provider_calls=calls,
        )
        return status is JobRunStatus.SUCCEEDED

    async def _publish(
        self,
        scope: DailyPriceScope,
        step: _Day,
        job_run_id: UUID,
        status: JobRunStatus,
        updated: list[SymbolId],
        failed: list[SymbolId],
        plan: _Plan,
    ) -> None:
        now = self._clock.now()
        events: list[DomainEvent] = [
            PricesUpdated(
                event_id=self._ids.new_id(),
                occurred_at=now,
                symbol_id=symbol_id.value,
                trading_day=step.day,
                last_price_date=step.day,
            )
            for symbol_id in updated
        ]
        # One per succeeded run, `symbol_ids` possibly empty, so the newest day of a catch-up
        # always carries `is_latest`.
        if status is JobRunStatus.SUCCEEDED:
            events.append(
                DailyPricesUpdated(
                    event_id=self._ids.new_id(),
                    occurred_at=now,
                    trading_day=step.day,
                    symbol_ids=[s.value for s in updated],
                    is_latest=step.is_latest,
                    job_run_id=job_run_id,
                )
            )
        # The fetch failed once for the whole run: only its first day announces it.
        if failed and step.first:
            stored_days = [plan.last_days[s] for s in failed if s in plan.last_days]
            events.append(
                PriceUpdateFailed(
                    event_id=self._ids.new_id(),
                    occurred_at=now,
                    scope="job_run",
                    symbol_ids=[s.value for s in failed],
                    reason=plan.fetched.reason,
                    data_as_of=min(stored_days, default=None),
                )
            )
        await scope.publisher.publish_all(events)
