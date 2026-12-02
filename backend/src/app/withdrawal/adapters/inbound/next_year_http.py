"""HTTP adapter of the Next-year preview: `GET /withdrawal/plan/next-year`."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.platform.database import DbSession
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_money
from app.withdrawal.adapters.outbound.stores import SqlWithdrawalYearRepository
from app.withdrawal.application.get_next_year_preview import GetNextYearPreview
from app.withdrawal.domain.next_year_preview import NextYearMonth, NextYearPreview

router = APIRouter()


class NextYearMonthResponse(BaseModel):
    month: str
    """`YYYY-MM`."""
    amount: Decimal
    """EUR, 2 dp."""

    @classmethod
    def of(cls, m: NextYearMonth) -> NextYearMonthResponse:
        return cls(month=m.month, amount=_eur(m.amount))


class NextYearPreviewResponse(BaseModel):
    """Twelve even months of the Yearly target; EUR amounts 2 dp. Nothing is stored. With
    `no-target`, `target` and `target_year` are null and `months` is empty."""

    year: int
    status: Literal["ok", "prefilled", "no-target"]
    """`prefilled`: the year had no target, so the year before's (`target_year`) is used."""
    target: Decimal | None
    target_year: int | None
    months: list[NextYearMonthResponse]
    total: Decimal
    """The sum of the months, computed by the server."""

    @classmethod
    def of(cls, p: NextYearPreview) -> NextYearPreviewResponse:
        return cls(
            year=p.year,
            status=p.status.value,
            target=None if p.target is None else _eur(p.target),
            target_year=p.target_year,
            months=[NextYearMonthResponse.of(m) for m in p.months],
            total=_eur(p.total),
        )


def _eur(money: Money) -> Decimal:
    return round_money(money.amount)


def _get_preview(request: Request, session: DbSession) -> GetNextYearPreview:
    return GetNextYearPreview(SqlWithdrawalYearRepository(session), request.app.state.clock)


@router.get("/plan/next-year")
async def get_next_year_preview(
    query: Annotated[GetNextYearPreview, Depends(_get_preview)],
) -> NextYearPreviewResponse:
    """The Next-year preview: the year after the current Withdrawal year (Amsterdam date) at its
    Yearly target divided by 12, December taking the leftover cents. No Suggested sales."""
    return NextYearPreviewResponse.of(await query())
