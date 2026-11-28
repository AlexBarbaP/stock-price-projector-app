"""Inbound entry point of the start-up Quoted-close fill: what the scheduler calls at start.

A run is one job correlation ID; an unhandled exception is reported through the error reporter
and re-raised, so the scheduler must catch it to keep going.
"""

import structlog
from fastapi import FastAPI

from app.marketdata.adapters.outbound.backfill_units import SqlBackfillUnits
from app.marketdata.application.commands.backfill_price_history import (
    BackfillPriceHistory,
    InFlightBackfills,
)
from app.marketdata.application.commands.fill_quoted_closes import FillQuotedCloses
from app.marketdata.application.ports.outbound.market_data_provider import MarketDataProvider
from app.marketdata.domain.trading_calendar import TradingCalendar
from app.platform.errors import reporting_unhandled_errors

JOB_SOURCE = "marketdata.quoted_close_fill"


async def run_quoted_close_fill(
    app: FastAPI, provider: MarketDataProvider, in_flight: InFlightBackfills
) -> None:
    state = app.state
    units = SqlBackfillUnits(state.session_factory, state.dispatcher.wake)
    backfill = BackfillPriceHistory(
        provider, units, state.clock, state.ids, TradingCalendar(), in_flight
    )
    run_id = state.ids.new_id()
    with structlog.contextvars.bound_contextvars(correlation_id=str(run_id)):
        async with reporting_unhandled_errors(state.error_reporter, JOB_SOURCE, run_id):
            await FillQuotedCloses(units, backfill)()
