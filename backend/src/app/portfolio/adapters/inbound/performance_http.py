"""HTTP adapter of the portfolio module: the daily performance series (spec 06)."""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.platform.database import DbSession
from app.portfolio.adapters.outbound.close_prices import MarketdataClosePrices
from app.portfolio.adapters.outbound.latest_prices import MarketdataLatestPrices
from app.portfolio.adapters.outbound.transactions import SqlTransactionReadModel
from app.portfolio.application.queries.performance import PortfolioPerformance
from app.portfolio.application.queries.views import PerformanceRow

# Needs a session: mounted on `api_v1`, which carries `require_session`.
router = APIRouter(prefix="/performance", tags=["performance"])


class PerformancePointResponse(BaseModel):
    """One day: Portfolio value and Net invested, euro, 2 dp; the difference in euro and as a
    percentage of Net invested (2 dp; null when Net invested is zero or less)."""

    date: dt.date
    value: Decimal
    net_invested: Decimal
    difference: Decimal
    difference_pct: Decimal | None

    @classmethod
    def of(cls, row: PerformanceRow) -> PerformancePointResponse:
        return cls(
            date=row.day,
            value=row.value,
            net_invested=row.net_invested,
            difference=row.difference,
            difference_pct=row.difference_pct,
        )


class PerformanceResponse(BaseModel):
    """The whole daily series, not paginated: one bounded result for one chart."""

    points: list[PerformancePointResponse]
    """One per day from the first Transaction to today; empty for an empty wallet. Past days use
    the last adjusted close on or before them; today uses the Latest price."""
    latest_price_date: dt.date | None
    """The Amsterdam date of the oldest Latest price among the Symbols held today; null when
    none."""
    prices_as_of: dt.datetime | None
    """The as-of of that price; null when none."""
    data_age_seconds: int | None
    """The age of that price, in seconds."""
    missing_prices: list[UUID]
    """Held Symbols with no price on at least one day; they add nothing to those days."""


def _performance(request: Request, session: DbSession) -> PortfolioPerformance:
    marketdata = request.app.state.marketdata_api
    return PortfolioPerformance(
        SqlTransactionReadModel(session),
        MarketdataClosePrices(marketdata),
        MarketdataLatestPrices(marketdata),
        request.app.state.clock,
    )


@router.get("")
async def get_performance(
    query: Annotated[PortfolioPerformance, Depends(_performance)],
) -> PerformanceResponse:
    """Portfolio value against Net invested, one point per day, with the data age."""
    view = await query()
    return PerformanceResponse(
        points=[PerformancePointResponse.of(p) for p in view.points],
        latest_price_date=view.latest_price_date,
        prices_as_of=view.prices_as_of,
        data_age_seconds=None if view.data_age is None else int(view.data_age.total_seconds()),
        missing_prices=[s.value for s in view.missing_prices],
    )
