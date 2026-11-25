"""HTTP adapter of the taxation module: Box 3 rates per year."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.platform.database import DbSession
from app.platform.problems import ProblemError, ValidationProblem
from app.shared_kernel import Money
from app.taxation.adapters.outbound.box3_rates import SqlBox3RatesReader, SqlBox3RatesRepository
from app.taxation.application.commands.save_box3_rates import SaveBox3Rates
from app.taxation.application.queries.list_box3_rates import ListBox3Rates
from app.taxation.domain.box3_rates import EUR, Box3Rates, InvalidBox3RatesError

# Needs a session: mounted on `api_v1`, which carries `require_session`.
router = APIRouter(prefix="/box3/rates", tags=["box3"])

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
            deemed_return=rates.deemed_return,
            allowance_per_person=rates.allowance_per_person.amount,
            rate=rates.rate,
            fiscal_partner=rates.fiscal_partner,
            owners_allocation=rates.owners_allocation,
        )


class Box3RatesListResponse(BaseModel):
    """Every year with rates, ordered by year: one bounded result, at most one row per year."""

    items: list[Box3RatesResponse]


def _save(session: DbSession, request: Request) -> SaveBox3Rates:
    return SaveBox3Rates(SqlBox3RatesRepository(session), request.app.state.clock)


def _list(session: DbSession) -> ListBox3Rates:
    return ListBox3Rates(SqlBox3RatesReader(session))


@router.get("")
async def list_box3_rates(
    query: Annotated[ListBox3Rates, Depends(_list)],
) -> Box3RatesListResponse:
    return Box3RatesListResponse(items=[Box3RatesResponse.of(r) for r in await query()])


@router.put(
    "/{year}",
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
        where = "path" if exc.field == "year" else "body"
        raise ProblemError(
            422,
            "Request validation failed.",
            errors=[{"loc": [where, exc.field], "msg": str(exc), "type": "value_error"}],
        ) from exc
    return Box3RatesResponse.of(rates)
