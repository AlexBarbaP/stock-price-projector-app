"""Inbound scheduler adapter of the marketdata module (APScheduler 3.x, in the app's event loop).

Three kinds of job, each run inside `reporting_unhandled_errors` and each unable to stop the
scheduler:

- the daily price job, a cron job at the Market data settings' `job_time` (Europe/Amsterdam);
- the startup run: first the Quoted-close fill (Symbols with stored days lacking a Quoted close
  are backfilled again, ADR 0055), then the daily use case itself (it resumes `pending`,
  `backfilling` and `failed` backfills, then catches up on missed trading days);
- one-off backfill jobs, queued after `SymbolAdded` is delivered (that is, after `AddSymbol`
  committed).

All three share one provider (`app.state.market_data_provider`) and one `InFlightBackfills`.
With no provider configured, no job is scheduled.
"""

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import time
from typing import Any
from uuid import UUID

import structlog

# APScheduler 3.x ships no type stubs.
from apscheduler.schedulers.asyncio import AsyncIOScheduler  # pyright: ignore[reportMissingTypeStubs]
from apscheduler.triggers.cron import CronTrigger  # pyright: ignore[reportMissingTypeStubs]
from fastapi import FastAPI

from app.marketdata.adapters.inbound.daily_job import JOB_SOURCE as DAILY_SOURCE
from app.marketdata.adapters.inbound.daily_job import run_daily_prices
from app.marketdata.adapters.inbound.quoted_close_fill import JOB_SOURCE as FILL_SOURCE
from app.marketdata.adapters.inbound.quoted_close_fill import run_quoted_close_fill
from app.marketdata.adapters.outbound.backfill_units import SqlBackfillUnits
from app.marketdata.adapters.outbound.settings import SqlMarketDataSettingsRepository
from app.marketdata.application.commands.backfill_price_history import (
    BackfillPriceHistory,
    InFlightBackfills,
)
from app.marketdata.application.ports.outbound.market_data_provider import MarketDataProvider
from app.marketdata.domain.trading_calendar import AMSTERDAM, TradingCalendar
from app.platform.errors import reporting_unhandled_errors
from app.shared_kernel.symbol_id import SymbolId

log = structlog.get_logger("marketdata_scheduler")

BACKFILL_SOURCE = "marketdata.backfill"
_DAILY_JOB_ID = "marketdata.daily_prices"
_STARTUP_JOB_ID = "marketdata.startup_catch_up"
# A run missed because the laptop slept is still worth running within a day.
_MISFIRE_GRACE_SECONDS = 24 * 3600
# At shutdown a running job gets this long to finish before it is cancelled.
_SHUTDOWN_GRACE_SECONDS = 30.0


class MarketDataScheduler:
    def __init__(self, app: FastAPI) -> None:
        self._app = app
        # Typed Any: the library is untyped, and everything it returns is used as a bool here.
        self._scheduler: Any = AsyncIOScheduler(timezone=AMSTERDAM)
        self._in_flight = InFlightBackfills()
        self._job_time: time | None = None
        self._running_jobs: set[asyncio.Task[Any]] = set()

    @property
    def running(self) -> bool:
        return bool(self._scheduler.running)

    @property
    def job_time(self) -> time | None:
        """The time of day the daily job is scheduled for; None while it is not scheduled."""
        return self._job_time

    @property
    def _provider(self) -> MarketDataProvider | None:
        return self._app.state.market_data_provider

    async def start(self) -> None:
        """Start the scheduler, schedule the daily job and run the startup resume/catch-up."""
        if self._provider is None:
            log.warning("marketdata_scheduler_no_provider")
            return
        async with self._app.state.session_factory() as session:
            settings = await SqlMarketDataSettingsRepository(session).get()
        self._scheduler.start()
        self.reschedule(settings.job_time)
        self._scheduler.add_job(self._run_startup, id=_STARTUP_JOB_ID)

    async def stop(self) -> None:
        """Stop starting jobs, wait for the running ones (they hold the engine), then shut down.

        A job still running after the grace period is cancelled; an interrupted backfill is
        resumed by the next startup.
        """
        if not self._scheduler.running:
            return
        self._scheduler.pause()
        running = set(self._running_jobs)
        if running:
            _, running = await asyncio.wait(running, timeout=_SHUTDOWN_GRACE_SECONDS)
        self._scheduler.shutdown(wait=False)
        for task in running:
            task.cancel()
        await asyncio.gather(*running, return_exceptions=True)
        self._job_time = None

    @asynccontextmanager
    async def _tracked(self) -> AsyncGenerator[None]:
        task = asyncio.current_task()
        if task is not None:
            self._running_jobs.add(task)
        try:
            yield
        finally:
            if task is not None:
                self._running_jobs.discard(task)

    def reschedule(self, job_time: time) -> None:
        """Move the daily cron job to `job_time` (a no-op while the scheduler is not running)."""
        if not self._scheduler.running:
            return
        self._scheduler.add_job(
            self._run_daily_prices,
            CronTrigger(hour=job_time.hour, minute=job_time.minute, timezone=AMSTERDAM),
            id=_DAILY_JOB_ID,
            replace_existing=True,
            coalesce=True,
            max_instances=1,
            misfire_grace_time=_MISFIRE_GRACE_SECONDS,
        )
        self._job_time = job_time

    def queue_backfill(self, symbol_id: UUID) -> None:
        """Queue a one-off backfill (a no-op while the scheduler is not running)."""
        if not self._scheduler.running:
            return
        self._scheduler.add_job(self._run_backfill, args=[symbol_id])

    async def _run_startup(self) -> None:
        """Fill missing Quoted closes, then the daily run (whose resume retries a failed fill)."""
        provider = self._provider
        if provider is None:
            return
        try:
            async with self._tracked():
                await run_quoted_close_fill(self._app, provider, self._in_flight)
        except Exception:
            # Already logged and reported by the entry point; the daily run still goes.
            log.warning("marketdata_job_failed", job=FILL_SOURCE)
        await self._run_daily_prices()

    async def _run_daily_prices(self) -> None:
        """The cron run and the startup run are the same use case (it catches up by itself)."""
        provider = self._provider
        if provider is None:
            return
        try:
            async with self._tracked():
                await run_daily_prices(self._app, provider, self._in_flight)
        except Exception:
            # Already logged and reported by the entry point; the scheduler carries on.
            log.warning("marketdata_job_failed", job=DAILY_SOURCE)

    async def _run_backfill(self, symbol_id: UUID) -> None:
        provider = self._provider
        if provider is None:
            return
        state = self._app.state
        backfill = BackfillPriceHistory(
            provider,
            SqlBackfillUnits(state.session_factory, state.dispatcher.wake),
            state.clock,
            state.ids,
            TradingCalendar(),
            self._in_flight,
        )
        run_id = state.ids.new_id()
        with structlog.contextvars.bound_contextvars(correlation_id=str(run_id)):
            try:
                async with (
                    self._tracked(),
                    reporting_unhandled_errors(state.error_reporter, BACKFILL_SOURCE, run_id),
                ):
                    await backfill(SymbolId(symbol_id))
            except Exception:
                log.warning("marketdata_job_failed", job=BACKFILL_SOURCE)
