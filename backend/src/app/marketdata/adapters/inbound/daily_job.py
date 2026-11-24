"""Inbound entry point of the daily price job: what a scheduler calls.

The scheduler (`scheduler.py`: cron at the job time, catch-up at startup) calls
`run_daily_prices`. A run is one job correlation ID, and an unhandled exception is reported
through the error reporter and then re-raised, so the scheduler must catch it to keep going.
"""

import structlog
from fastapi import FastAPI

from app.marketdata.adapters.outbound.backfill_units import SqlBackfillUnits
from app.marketdata.adapters.outbound.daily_price_units import SqlDailyPriceUnits
from app.marketdata.application.commands.backfill_price_history import (
    BackfillPriceHistory,
    InFlightBackfills,
)
from app.marketdata.application.commands.update_daily_prices import UpdateDailyPrices
from app.marketdata.application.ports.outbound.market_data_provider import MarketDataProvider
from app.marketdata.domain.trading_calendar import TradingCalendar
from app.platform.errors import reporting_unhandled_errors

JOB_SOURCE = "marketdata.daily_prices"


def build_update_daily_prices(
    app: FastAPI, provider: MarketDataProvider, in_flight: InFlightBackfills | None = None
) -> UpdateDailyPrices:
    state = app.state
    backfill = BackfillPriceHistory(
        provider,
        SqlBackfillUnits(state.session_factory, state.dispatcher.wake),
        state.clock,
        state.ids,
        TradingCalendar(),
        in_flight,
    )
    return UpdateDailyPrices(
        provider,
        SqlDailyPriceUnits(state.session_factory, state.dispatcher.wake),
        backfill,
        state.clock,
        state.ids,
        TradingCalendar(),
    )


async def run_daily_prices(
    app: FastAPI, provider: MarketDataProvider, in_flight: InFlightBackfills | None = None
) -> None:
    """One run of the daily update (with catch-up), logged under its own correlation ID."""
    run_id = app.state.ids.new_id()
    with structlog.contextvars.bound_contextvars(correlation_id=str(run_id)):
        async with reporting_unhandled_errors(app.state.error_reporter, JOB_SOURCE, run_id):
            await build_update_daily_prices(app, provider, in_flight)()
