"""HTTP adapter of the portfolio module: Holdings and totals at the Latest prices."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.platform.database import DbSession
from app.platform.problems import ProblemDetails, ProblemError, ValidationProblem
from app.portfolio.adapters.inbound.holdings_wiring import build_get_holding, build_get_holdings
from app.portfolio.application.errors import HoldingNotFoundError
from app.portfolio.application.queries.holdings import GetHolding, GetHoldings
from app.portfolio.application.queries.views import HoldingRow
from app.portfolio.domain.valuation import HoldingsTotals
from app.shared_kernel.symbol_id import SymbolId

# Needs a session: mounted on `api_v1`, which carries `require_session`.
router = APIRouter(prefix="/holdings", tags=["holdings"])


class HoldingResponse(BaseModel):
    """One Symbol's Holding. Shares 6 dp; average cost and price 4 dp; money 2 dp; the
    percentage 2 dp. Fees are outside the cost basis and the gains (gains are before fees).
    Without a price yet, the value, unrealized gain, price, its as-of and data age are null."""

    symbol_id: UUID
    name: str | None
    isin: str | None
    shares: Decimal
    average_cost: Decimal
    cost_basis: Decimal
    current_value: Decimal | None
    unrealized_gain: Decimal | None
    unrealized_gain_pct: Decimal | None
    """Unrealized gain as a percentage of the cost basis; null when the basis is zero."""
    realized_gain: Decimal
    dividends: Decimal
    fees_paid: Decimal
    price: Decimal | None
    """The Latest price used for the current value."""
    price_as_of: datetime | None
    data_age_seconds: int | None

    @classmethod
    def of(cls, row: HoldingRow) -> HoldingResponse:
        return cls(
            symbol_id=row.symbol_id.value,
            name=row.name,
            isin=row.isin,
            shares=row.shares,
            average_cost=row.average_cost,
            cost_basis=row.cost_basis,
            current_value=row.current_value,
            unrealized_gain=row.unrealized_gain,
            unrealized_gain_pct=row.unrealized_gain_pct,
            realized_gain=row.realized_gain,
            dividends=row.dividends,
            fees_paid=row.fees_paid,
            price=row.price,
            price_as_of=row.price_as_of,
            data_age_seconds=None if row.data_age is None else int(row.data_age.total_seconds()),
        )


class HoldingsTotalsResponse(BaseModel):
    """Sums over every Holding, rounded once. Current value and unrealized gain cover the
    Holdings that have a value; fees paid include fees without a Symbol."""

    cost_basis: Decimal
    current_value: Decimal
    unrealized_gain: Decimal
    unrealized_gain_pct: Decimal | None
    realized_gain: Decimal
    dividends: Decimal
    fees_paid: Decimal

    @classmethod
    def of(cls, totals: HoldingsTotals) -> HoldingsTotalsResponse:
        return cls(
            cost_basis=totals.cost_basis,
            current_value=totals.current_value,
            unrealized_gain=totals.unrealized_gain,
            unrealized_gain_pct=totals.unrealized_gain_pct,
            realized_gain=totals.realized_gain,
            dividends=totals.dividends,
            fees_paid=totals.fees_paid,
        )


class HoldingsResponse(BaseModel):
    rows: list[HoldingResponse]
    """Every Symbol with Transactions, closed positions included, by name."""
    totals: HoldingsTotalsResponse
    prices_as_of: datetime | None
    """The oldest price as-of among the held Symbols."""
    data_age_seconds: int | None
    """The age of the price at `prices_as_of`, in seconds; null when no held Symbol has a price."""
    incomplete: bool
    """True when a held Symbol has no price yet, so the totals miss its value."""
    held_count: int = 0
    """How many Symbols have shares left; closed positions are not counted."""


def _get_holdings(request: Request, session: DbSession) -> GetHoldings:
    return build_get_holdings(session, request.app.state.marketdata_api)


def _get_holding(request: Request, session: DbSession) -> GetHolding:
    return build_get_holding(session, request.app.state.marketdata_api)


@router.get("")
async def list_holdings(
    query: Annotated[GetHoldings, Depends(_get_holdings)],
) -> HoldingsResponse:
    """Every Holding and the portfolio totals at the Latest prices, with data age."""
    view = await query()
    return HoldingsResponse(
        rows=[HoldingResponse.of(r) for r in view.rows],
        totals=HoldingsTotalsResponse.of(view.totals),
        prices_as_of=view.prices_as_of,
        data_age_seconds=None if view.data_age is None else int(view.data_age.total_seconds()),
        incomplete=view.incomplete,
        held_count=view.held_count,
    )


@router.get(
    "/{symbol_id}",
    responses={
        404: {"model": ProblemDetails, "description": "No Transaction references the Symbol"},
        422: {"model": ValidationProblem, "description": "Malformed Symbol ID"},
    },
)
async def get_holding(
    symbol_id: UUID,
    query: Annotated[GetHolding, Depends(_get_holding)],
    on: date | None = None,
    leaving_out: UUID | None = None,
) -> HoldingResponse:
    """One Symbol's Holding at its Latest price, with data age. `on` counts only Transactions
    up to that trade date (the shares a new order on that date is checked against);
    `leaving_out` leaves one Transaction out (the one an edit replaces). A filtered row is a
    what-if: only `shares` is meaningful (floored at zero when a sale is no longer covered);
    its cost, gain, value and fee fields describe no real position."""
    try:
        row = await query(SymbolId(symbol_id), on, leaving_out)
    except HoldingNotFoundError as e:
        raise ProblemError(404, "No transactions for this Symbol.") from e
    return HoldingResponse.of(row)
