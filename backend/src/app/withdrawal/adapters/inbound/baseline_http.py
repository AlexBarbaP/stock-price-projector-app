"""HTTP adapter of the Baseline comparison: `GET /withdrawal/baseline`."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel

from app.platform.pagination import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, CursorPage
from app.platform.problems import (
    ProblemDetails,
    ProblemError,
    ValidationProblem,
    invalid_cursor_problem,
)
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_money, round_percent, round_price, round_quantity
from app.withdrawal.adapters.outbound.baseline_inputs import (
    MarketdataFirstCloses,
    PortfolioApiSaleHistory,
)
from app.withdrawal.application.errors import CurrencyNotSupportedError, InvalidCursorError
from app.withdrawal.application.get_baseline import (
    GetBaseline,
    MissingCloseReason,
    missing_close_reason,
)
from app.withdrawal.domain.baseline_comparison import (
    BaselineComparison,
    BaselineMonth,
    SymbolBaseline,
)

router = APIRouter()


class BaselineMonthResponse(BaseModel):
    month: int
    close: Decimal
    """The First trading-day close, EUR, 4 dp."""
    amount: Decimal
    """The euros the baseline sells that month, EUR, 2 dp."""

    @classmethod
    def of(cls, m: BaselineMonth) -> BaselineMonthResponse:
        return cls(month=m.month, close=_price(m.close), amount=_eur(m.amount))


class MissingMonthResponse(BaseModel):
    month: int
    reason: MissingCloseReason
    """`not-yet`: the current month has no First trading-day close yet. `no-close`: a past
    month the stored prices do not cover."""


class SymbolBaselineResponse(BaseModel):
    """EUR amounts 2 dp, prices 4 dp, percent 2 dp. The baseline figures are null with status
    `no-closes`: the Symbol has no close in the range, so it stays out of the totals."""

    symbol_id: UUID
    status: Literal["compared", "no-closes"]
    shares_sold: Decimal
    actual_average_price: Decimal
    actual_proceeds: Decimal
    baseline_average_price: Decimal | None
    baseline_proceeds: Decimal | None
    difference: Decimal | None
    """Actual minus baseline proceeds; positive when the owner's timing beat the baseline."""
    difference_percent: Decimal | None
    """The difference as a percentage of the baseline proceeds."""
    baseline_months: list[BaselineMonthResponse]
    missing_months: list[MissingMonthResponse]

    @classmethod
    def of(cls, s: SymbolBaseline, year: int, today: date) -> SymbolBaselineResponse:
        return cls(
            symbol_id=s.symbol_id.value,
            status="compared" if s.baseline_months else "no-closes",
            shares_sold=round_quantity(s.shares_sold),
            actual_average_price=_price(s.actual_average_price),
            actual_proceeds=_eur(s.actual_proceeds),
            baseline_average_price=_opt(s.baseline_average_price, _price),
            baseline_proceeds=_opt(s.baseline_proceeds, _eur),
            difference=_opt(s.difference, _eur),
            difference_percent=_percent(s.difference_percent),
            baseline_months=[BaselineMonthResponse.of(m) for m in s.baseline_months],
            missing_months=[
                MissingMonthResponse(month=m, reason=missing_close_reason(year, m, today))
                for m in s.missing_months
            ],
        )


class BaselineTotalsResponse(BaseModel):
    """Sums over the compared Symbols only (`compared_symbol_ids`); a Symbol with no closes is
    left out. The amounts are null for a year with `status` `no-comparison`, never 0."""

    compared_symbol_ids: list[UUID]
    actual_proceeds: Decimal | None
    baseline_proceeds: Decimal | None
    difference: Decimal | None
    difference_percent: Decimal | None

    @classmethod
    def of(cls, c: BaselineComparison) -> BaselineTotalsResponse:
        compared = [s.symbol_id.value for s in c.symbols if s.baseline_months]
        if not c.has_comparison:
            return cls(
                compared_symbol_ids=compared,
                actual_proceeds=None,
                baseline_proceeds=None,
                difference=None,
                difference_percent=None,
            )
        return cls(
            compared_symbol_ids=compared,
            actual_proceeds=_eur(c.actual_proceeds),
            baseline_proceeds=_eur(c.baseline_proceeds),
            difference=_eur(c.difference),
            difference_percent=_percent(c.difference_percent),
        )


class BaselineYearResponse(BaseModel):
    """One year with sales. The comparison range runs from `first_month` (the first month with
    a sale) to December, or to the current month for the current year."""

    year: int
    first_month: int
    last_month: int
    status: Literal["compared", "no-comparison"] = "compared"
    """`no-comparison`: the year has sales but no Symbol had a close in the range, so there is
    nothing to compare and the totals are null."""
    symbols: list[SymbolBaselineResponse]
    totals: BaselineTotalsResponse

    @classmethod
    def of(cls, c: BaselineComparison, today: date) -> BaselineYearResponse:
        return cls(
            year=c.year,
            first_month=c.first_month,
            last_month=c.last_month,
            status="compared" if c.has_comparison else "no-comparison",
            symbols=[SymbolBaselineResponse.of(s, c.year, today) for s in c.symbols],
            totals=BaselineTotalsResponse.of(c),
        )


def _eur(money: Money) -> Decimal:
    return round_money(money.amount)


def _price(money: Money) -> Decimal:
    return round_price(money.amount)


def _percent(value: Decimal | None) -> Decimal | None:
    return None if value is None else round_percent(value)


def _opt(money: Money | None, shown: Callable[[Money], Decimal]) -> Decimal | None:
    return None if money is None else shown(money)


class CurrencyNotSupportedProblem(ProblemDetails):
    """A 422: a Symbol's Quoted closes are not in EUR."""

    symbol_id: UUID
    currency: str


async def _currency_problem(request: Request, e: CurrencyNotSupportedError) -> ProblemError:
    summaries = await request.app.state.marketdata_api.symbol_summaries([e.symbol_id])
    summary = summaries.get(e.symbol_id)
    name = summary.ticker if summary is not None else "The Symbol"
    return ProblemError(
        422,
        f"{name} is quoted in {e.currency}; the app handles EUR only.",
        type="currency-not-supported",
        symbol_id=e.symbol_id.value,
        currency=str(e.currency),
    )


def _get_baseline(request: Request) -> GetBaseline:
    state = request.app.state
    return GetBaseline(
        PortfolioApiSaleHistory(state.portfolio_api),
        MarketdataFirstCloses(state.marketdata_api),
        state.clock,
    )


@router.get(
    "/baseline",
    responses={
        422: {
            "model": ValidationProblem | CurrencyNotSupportedProblem,
            "description": "Invalid cursor or limit, or a Symbol not quoted in EUR",
        }
    },
)
async def list_withdrawal_baseline(
    request: Request,
    query: Annotated[GetBaseline, Depends(_get_baseline)],
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
) -> CursorPage[BaselineYearResponse]:
    """One item per year with sales, latest first: each Symbol's actual average price and
    proceeds against the equal-monthly baseline at each month's First trading-day close, and
    the year's totals over the compared Symbols."""
    try:
        page = await query(cursor=cursor, limit=limit)
    except InvalidCursorError as e:
        raise invalid_cursor_problem() from e
    except CurrencyNotSupportedError as e:
        raise await _currency_problem(request, e) from e
    return CursorPage[BaselineYearResponse](
        items=[BaselineYearResponse.of(c, page.today) for c in page.items],
        next_cursor=page.next_cursor,
    )
