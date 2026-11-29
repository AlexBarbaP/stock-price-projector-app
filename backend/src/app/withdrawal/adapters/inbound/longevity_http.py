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
    until_year: int | None = None
    """The End year: the calendar year the lifetime runs out in, counted from the owner's
    current month ("until about 2045"). Set on a Longevity projection only."""

    @classmethod
    def of(
        cls, lifetime: ProjectedLifetime, until_year: int | None = None
    ) -> ProjectedLifetimeResponse:
        return cls(
            years=lifetime.years,
            months=lifetime.months,
            beyond_horizon=lifetime.beyond_horizon,
            until_year=until_year,
        )


class ValuePercentilesResponse(BaseModel):
    """The projected portfolio value after `year - current year` full years of withdrawals,
    counted from today's month (the current year: today's value), over the paths, EUR, 2 dp,
    at most EUR 10^15 (a runaway drift is capped)."""

    year: int
    p10: Decimal
    p50: Decimal
    p90: Decimal


def _lifetime(p: LongevityProjection, lifetime: ProjectedLifetime) -> ProjectedLifetimeResponse:
    return ProjectedLifetimeResponse.of(lifetime, p.until_year(lifetime))


def _percentiles(p: LongevityProjection) -> list[ValuePercentilesResponse]:
    points: list[ValuePercentilesResponse] = []
    for values in p.yearly_values:
        year = p.calendar_year(values)
        if year is not None:
            points.append(
                ValuePercentilesResponse(
                    year=year,
                    p10=round_money(values.p10),
                    p50=round_money(values.p50),
                    p90=round_money(values.p90),
                )
            )
    return points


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
    percentiles: list[ValuePercentilesResponse] = []
    """Value percentiles: per year from the current one, the 10th, 50th and 90th percentile of
    the projected value after that many years of withdrawals; empty without a simulation."""
    median_zero_year: int | None = None
    """The first year in `percentiles` whose median value is zero (the table stops there);
    null when the median never reaches zero."""
    holdings_value: Decimal | None = None
    """Assumption: the holdings value the paths start from, EUR; 0 with no holdings, null without
    a projection."""
    monthly_withdrawal: Decimal | None = None
    """Assumption: target / 12, EUR; null without a projection."""
    seeded: bool = True
    """Assumption: the paths are seeded, so the same inputs give the same projection."""
    inflation_adjusted: bool = False
    """Assumption: the withdrawals are not adjusted for inflation."""

    @classmethod
    def of(cls, p: LongevityProjection) -> LongevityResponse:
        percentiles = _percentiles(p)
        return cls(
            status=p.status,
            target=None if p.target is None else round_money(p.target.amount),
            what_if=p.what_if,
            median=None if p.result is None else _lifetime(p, p.result.median),
            pessimistic=None if p.result is None else _lifetime(p, p.result.pessimistic),
            pessimistic_percentile=p.pessimistic_percentile,
            paths=p.paths,
            horizon_months=p.horizon_months,
            history_start=p.history_start,
            last_price_date=p.last_price_date,
            drift_annual=p.drift_annual,
            volatility_annual=p.volatility_annual,
            percentiles=percentiles,
            median_zero_year=next((v.year for v in percentiles if v.p50 == 0), None),
            holdings_value=None
            if p.holdings_value is None
            else round_money(p.holdings_value.amount),
            monthly_withdrawal=None
            if p.monthly_withdrawal is None
            else round_money(p.monthly_withdrawal.amount),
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
