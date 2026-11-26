"""HTTP adapter of the Longevity projection and the Lifetime snapshots (spec 11).

Needs a session: mounted on `api_v1`, which carries `require_session`.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel

from app.platform.database import DbSession
from app.platform.pagination import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, CursorPage
from app.platform.problems import ValidationProblem, invalid_cursor_problem
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_money
from app.withdrawal.adapters.inbound.wiring import project_longevity
from app.withdrawal.adapters.outbound.lifetime_snapshots import SqlLifetimeSnapshots
from app.withdrawal.adapters.outbound.stores import SqlWithdrawalYearRepository
from app.withdrawal.application.errors import InvalidCursorError
from app.withdrawal.application.get_lifetime_snapshots import GetLifetimeSnapshots
from app.withdrawal.application.lifetime_snapshot_view import LifetimeSnapshotView
from app.withdrawal.application.longevity_results import LongevityProjection, LongevityStatus
from app.withdrawal.application.project_longevity import ProjectLongevity
from app.withdrawal.domain.longevity import ProjectedLifetime
from app.withdrawal.domain.withdrawal_year import YEAR_CURRENCY

router = APIRouter(prefix="/withdrawal", tags=["withdrawal"])

type WhatIfTarget = Annotated[
    Decimal | None,
    Query(ge=0, max_digits=12, decimal_places=2, allow_inf_nan=False),
]


class ProjectedLifetimeResponse(BaseModel):
    years: Decimal
    """Full monthly withdrawals paid ÷ 12, 1 decimal; the horizon in years when beyond it."""
    months: int
    beyond_horizon: bool
    """Still paying at the horizon: show as, for example, "50+ years"."""

    @classmethod
    def of(cls, lifetime: ProjectedLifetime) -> ProjectedLifetimeResponse:
        return cls(
            years=lifetime.years, months=lifetime.months, beyond_horizon=lifetime.beyond_horizon
        )


class LongevityResponse(BaseModel):
    """`median` and `pessimistic` are set only with `status` `ok`; the history fields only when
    a simulation ran (not with no holdings)."""

    status: LongevityStatus
    target: Decimal | None
    """The yearly target used, EUR."""
    what_if: bool
    """True when `target` came from the query (never stored)."""
    median: ProjectedLifetimeResponse | None
    pessimistic: ProjectedLifetimeResponse | None
    pessimistic_percentile: int
    paths: int
    horizon_months: int
    history_start: date | None
    """First day of the combined value series (the Max period of every held ETF)."""
    last_price_date: date | None
    drift_annual: Decimal | None
    volatility_annual: Decimal | None

    @classmethod
    def of(cls, p: LongevityProjection) -> LongevityResponse:
        return cls(
            status=p.status,
            target=None if p.target is None else round_money(p.target.amount),
            what_if=p.what_if,
            median=None if p.result is None else ProjectedLifetimeResponse.of(p.result.median),
            pessimistic=None
            if p.result is None
            else ProjectedLifetimeResponse.of(p.result.pessimistic),
            pessimistic_percentile=p.pessimistic_percentile,
            paths=p.paths,
            horizon_months=p.horizon_months,
            history_start=p.history_start,
            last_price_date=p.last_price_date,
            drift_annual=p.drift_annual,
            volatility_annual=p.volatility_annual,
        )


class LifetimeSnapshotItem(BaseModel):
    year: int
    target: Decimal
    """The year's saved Yearly target, EUR."""
    median: ProjectedLifetimeResponse
    pessimistic: ProjectedLifetimeResponse
    horizon_months: int
    computed_at: datetime

    @classmethod
    def of(cls, s: LifetimeSnapshotView) -> LifetimeSnapshotItem:
        return cls(
            year=s.year,
            target=round_money(s.target.amount),
            median=ProjectedLifetimeResponse.of(s.median),
            pessimistic=ProjectedLifetimeResponse.of(s.pessimistic),
            horizon_months=s.horizon_months,
            computed_at=s.computed_at,
        )


def _project(request: Request, session: DbSession) -> ProjectLongevity:
    state = request.app.state
    return project_longevity(
        SqlWithdrawalYearRepository(session),
        state.portfolio_api,
        state.marketdata_api,
        state.valuation_api,
        state.clock,
        state.longevity_cache,
        state.compute,
    )


def _snapshots(session: DbSession) -> GetLifetimeSnapshots:
    return GetLifetimeSnapshots(SqlLifetimeSnapshots(session))


@router.get("/longevity", responses={422: {"model": ValidationProblem}})
async def get_withdrawal_longevity(
    query: Annotated[ProjectLongevity, Depends(_project)], target: WhatIfTarget = None
) -> LongevityResponse:
    """How long the current holdings last at the current year's Yearly target, or at a what-if
    `target` (EUR, never stored). Without either: `status` `no-target`."""
    what_if = None if target is None else Money(target, YEAR_CURRENCY)
    return LongevityResponse.of(await query(what_if))


@router.get(
    "/lifetime-snapshots",
    responses={422: {"model": ValidationProblem, "description": "Invalid cursor or limit"}},
)
async def list_withdrawal_lifetime_snapshots(
    query: Annotated[GetLifetimeSnapshots, Depends(_snapshots)],
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
) -> CursorPage[LifetimeSnapshotItem]:
    """One Lifetime snapshot per year at its saved target, latest year first."""
    try:
        page = await query(cursor=cursor, limit=limit)
    except InvalidCursorError as e:
        raise invalid_cursor_problem() from e
    return CursorPage[LifetimeSnapshotItem](
        items=[LifetimeSnapshotItem.of(s) for s in page.items], next_cursor=page.next_cursor
    )
