"""HTTP adapter of the taxation module: Box 3 rates per year and the Box 3 estimate."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field

from app.platform.database import DbSession
from app.platform.problems import ProblemDetails, ProblemError, ValidationProblem
from app.shared_kernel import Money
from app.shared_kernel.rounding import round_money
from app.taxation.adapters.outbound.box3_rates import SqlBox3RatesReader, SqlBox3RatesRepository
from app.taxation.adapters.outbound.close_prices import MarketdataClosePrices
from app.taxation.adapters.outbound.holding_movements import SqlSharesHeldReader
from app.taxation.adapters.outbound.symbol_names import MarketdataSymbolNames
from app.taxation.application.commands.delete_box3_rates import DeleteBox3Rates
from app.taxation.application.commands.save_box3_rates import SaveBox3Rates
from app.taxation.application.queries.box3_estimate import (
    Box3EstimateLine,
    Box3EstimateView,
    CurrencyNotSupportedError,
    EstimateBox3,
    NoTaxReason,
)
from app.taxation.application.queries.list_box3_rates import ListBox3Rates
from app.taxation.domain.box3_rates import (
    EUR,
    FRACTION_DP,
    Box3Rates,
    InvalidBox3RatesError,
)

# Needs a session: mounted on `api_v1`, which carries `require_session`.
router = APIRouter(prefix="/box3", tags=["box3"])

_Fraction = Annotated[Decimal, Field(ge=0, le=1, decimal_places=6)]


class Box3RatesBody(BaseModel):
    """The year's rates as the owner enters them. Fractions are 0 to 1 (0.36 is 36 %)."""

    deemed_return: _Fraction
    allowance_per_person: Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]
    """Tax-free allowance per person, euro."""
    rate: _Fraction
    fiscal_partner: bool
    owners_allocation: _Fraction | None = None
    """Owner's share of the Box 3 base. Omitted: 1 without a partner, 0.5 with one."""


def _fraction_dp(value: Decimal) -> Decimal:
    """A fraction at the stored scale, so PUT and GET show the same text."""
    return value.quantize(Decimal(1).scaleb(-FRACTION_DP))


class Box3RatesResponse(BaseModel):
    year: int
    deemed_return: Decimal
    allowance_per_person: Decimal
    rate: Decimal
    fiscal_partner: bool
    owners_allocation: Decimal

    @classmethod
    def of(cls, rates: Box3Rates) -> Box3RatesResponse:
        return cls(
            year=rates.year,
            deemed_return=_fraction_dp(rates.deemed_return),
            allowance_per_person=round_money(rates.allowance_per_person.amount),
            rate=_fraction_dp(rates.rate),
            fiscal_partner=rates.fiscal_partner,
            owners_allocation=_fraction_dp(rates.owners_allocation),
        )


class Box3RatesListResponse(BaseModel):
    """Every year with rates, newest first: one bounded result, at most one row per year."""

    items: list[Box3RatesResponse]
    years_without_rates: list[int]
    """Next year and this year, newest first, when no rates are entered for them (the "No
    rates set" rows)."""
    current_year: int
    """This year by the server's clock: the default tax year of the Box 3 page."""
    last_year: int
    """Next year by the server's clock: the newest year the estimate accepts."""


def _save(session: DbSession, request: Request) -> SaveBox3Rates:
    return SaveBox3Rates(SqlBox3RatesRepository(session), request.app.state.clock)


def _list(session: DbSession, request: Request) -> ListBox3Rates:
    return ListBox3Rates(SqlBox3RatesReader(session), request.app.state.clock)


def _delete(session: DbSession, request: Request) -> DeleteBox3Rates:
    return DeleteBox3Rates(SqlBox3RatesRepository(session), request.app.state.clock)


@router.get("/rates")
async def list_box3_rates(
    query: Annotated[ListBox3Rates, Depends(_list)],
) -> Box3RatesListResponse:
    listed = await query()
    return Box3RatesListResponse(
        items=[Box3RatesResponse.of(r) for r in listed.items],
        years_without_rates=list(listed.years_without_rates),
        current_year=listed.current_year,
        last_year=listed.last_year,
    )


@router.put(
    "/rates/{year}",
    responses={422: {"model": ValidationProblem, "description": "Invalid year or rates"}},
)
async def put_box3_rates(
    year: int,
    body: Box3RatesBody,
    command: Annotated[SaveBox3Rates, Depends(_save)],
) -> Box3RatesResponse:
    """Create or replace the rates of `year`."""
    try:
        rates = await command(
            year=year,
            deemed_return=body.deemed_return,
            allowance_per_person=Money(body.allowance_per_person, EUR),
            rate=body.rate,
            fiscal_partner=body.fiscal_partner,
            owners_allocation=body.owners_allocation,
        )
    except InvalidBox3RatesError as exc:
        raise _refused(exc) from exc
    return Box3RatesResponse.of(rates)


@router.delete(
    "/rates/{year}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={422: {"model": ValidationProblem, "description": "Invalid year"}},
)
async def delete_box3_rates(
    year: int,
    command: Annotated[DeleteBox3Rates, Depends(_delete)],
) -> None:
    """Remove the rates of `year` (2000 to next year). A year without rates is a no-op."""
    try:
        await command(year)
    except InvalidBox3RatesError as exc:
        raise _refused(exc) from exc


def _refused(exc: InvalidBox3RatesError) -> ProblemError:
    where = "path" if exc.field == "year" else "body"
    return ProblemError(
        422,
        "Request validation failed.",
        errors=[{"loc": [where, exc.field], "msg": str(exc), "type": "value_error"}],
    )


class CurrencyProblem(ProblemDetails):
    """A held Symbol is quoted in a currency other than EUR (`currency-not-supported`)."""

    symbol_id: str
    currency: str


class Box3EstimateLineResponse(BaseModel):
    """One Symbol held at the start of 1 January. Price, its date and value are null when the
    price is missing. Shares 6 dp, price 4 dp (euro per share), value 2 dp."""

    symbol_id: UUID
    name: str | None
    """The Symbol's name; null when Market Data does not know it."""
    ticker: str | None
    isin: str | None
    """The Symbol's ISIN; null when Market Data does not know it."""
    shares: Decimal
    price: Decimal | None
    """The last adjusted close on or before 1 January."""
    price_date: date | None
    value: Decimal | None

    @classmethod
    def of(cls, line: Box3EstimateLine) -> Box3EstimateLineResponse:
        return cls(
            symbol_id=line.symbol_id.value,
            name=line.name,
            ticker=line.ticker,
            isin=None if line.isin is None else str(line.isin),
            shares=line.shares,
            price=line.price,
            price_date=line.price_date,
            value=None if line.value is None else line.value.amount,
        )


class Box3EstimateResponse(BaseModel):
    """The Box 3 estimate for a year, in EUR (2 dp). Always an estimate, never an assessment.

    With 1 January not reached (`date_not_reached`), without rates for the year (`no_rates`) or
    with a held Symbol's price missing (`price_missing`), the tax figures are null (and with
    1 January not reached there are no lines and the value is 0).
    """

    year: int
    first_year: int | None
    """Year of the earliest holding movement; null when there is none."""
    last_year: int
    """Next year by the server's clock: the newest year the estimate accepts."""
    is_estimate: Literal[True]
    value_date: date
    """1 January of `year`: holdings from trades dated before it, last close on or before it."""
    value_date_reached: bool
    """False while 1 January is still ahead: no lines, value 0 and `no_tax_reason`
    `date_not_reached`; the year's rates are still given."""
    value_on_1_january: Decimal
    lines: list[Box3EstimateLineResponse]
    rates: Box3RatesResponse | None
    household_allowance: Decimal | None
    base: Decimal | None
    deemed_return_amount: Decimal | None
    """Base times the deemed return, euro; null when there is no tax figure."""
    household_tax: Decimal | None
    owners_share: Decimal | None
    no_tax_reason: NoTaxReason | None

    @classmethod
    def of(cls, view: Box3EstimateView) -> Box3EstimateResponse:
        def amount(money: Money | None) -> Decimal | None:
            return None if money is None else money.amount

        return cls(
            year=view.year,
            is_estimate=True,
            first_year=view.first_year,
            last_year=view.last_year,
            value_date=view.value_date,
            value_date_reached=view.value_date_reached,
            value_on_1_january=view.value_on_1_january.amount,
            lines=[Box3EstimateLineResponse.of(line) for line in view.lines],
            rates=None if view.rates is None else Box3RatesResponse.of(view.rates),
            household_allowance=amount(view.household_allowance),
            base=amount(view.base),
            deemed_return_amount=amount(view.deemed_return_amount),
            household_tax=amount(view.household_tax),
            owners_share=amount(view.owners_share),
            no_tax_reason=view.no_tax_reason,
        )


def _estimate(session: DbSession, request: Request) -> EstimateBox3:
    return EstimateBox3(
        SqlSharesHeldReader(session),
        SqlBox3RatesReader(session),
        MarketdataClosePrices(request.app.state.marketdata_api),
        MarketdataSymbolNames(request.app.state.marketdata_api),
        request.app.state.clock,
    )


@router.get(
    "/estimates/{year}",
    responses={
        422: {
            "model": CurrencyProblem | ValidationProblem,
            "description": "Year out of range, or a held Symbol quoted in another currency",
        }
    },
)
async def get_box3_estimate(
    year: int,
    query: Annotated[EstimateBox3, Depends(_estimate)],
) -> Box3EstimateResponse:
    """The Box 3 estimate for `year` (2000 to next year): the value on 1 January, its lines,
    the rates used, the household tax and the owner's share."""
    try:
        view = await query(year)
    except InvalidBox3RatesError as exc:
        raise _refused(exc) from exc
    except CurrencyNotSupportedError as exc:
        raise ProblemError(
            422,
            str(exc),
            type="currency-not-supported",
            symbol_id=str(exc.symbol_id.value),
            currency=str(exc.currency),
        ) from exc
    return Box3EstimateResponse.of(view)
