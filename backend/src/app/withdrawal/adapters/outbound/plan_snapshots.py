"""SQLAlchemy storage of Plan snapshots: one insert per table, loaded with IN-list queries."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, insert, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.adapters.outbound.tables import (
    PlanMonthRow,
    PlanSaleRow,
    PlanSkipRow,
    PlanSnapshotRow,
)
from app.withdrawal.application.ports.outbound.plan_snapshots import PlanSnapshotSummary
from app.withdrawal.domain.plan import (
    EUR,
    NothingToSellReason,
    Plan,
    PlanMonth,
    PlanMonthKind,
    SkippedEtf,
    SkipReason,
    SuggestedSale,
)
from app.withdrawal.domain.plan_snapshot import PlanSnapshot, PlanTrigger
from app.withdrawal.domain.portfolio_label import ValuationLabel


def _money(amount: Decimal | None) -> Money | None:
    return None if amount is None else Money(amount, EUR)


def _snapshot_values(s: PlanSnapshot) -> dict[str, Any]:
    plan = s.plan
    return {
        "id": s.snapshot_id,
        "year": s.year,
        "created_at": s.created_at,
        "trigger": s.trigger.value,
        "inputs_fingerprint": s.inputs_fingerprint,
        "plan_date": plan.today,
        "target": plan.target.amount,
        "portfolio_score": plan.portfolio_score,
        "portfolio_label": None if plan.portfolio_label is None else plan.portfolio_label.value,
        "multiplier": plan.multiplier,
        "withdrawn_so_far": plan.withdrawn_so_far.amount,
        "projected_year_end": plan.projected_year_end.amount,
        "shortfall": plan.shortfall.amount,
    }


def _month_values(snapshot_id: UUID, m: PlanMonth) -> dict[str, Any]:
    return {
        "snapshot_id": snapshot_id,
        "month": m.month,
        "kind": m.kind.value,
        "withdrawn": m.withdrawn.amount,
        "amount": None if m.amount is None else m.amount.amount,
        "still_to_sell": None if m.still_to_sell is None else m.still_to_sell.amount,
        "nothing_to_sell": None if m.nothing_to_sell is None else m.nothing_to_sell.value,
    }


def _month(row: PlanMonthRow) -> PlanMonth:
    return PlanMonth(
        month=row.month,
        kind=PlanMonthKind(row.kind),
        withdrawn=Money(row.withdrawn, EUR),
        amount=_money(row.amount),
        still_to_sell=_money(row.still_to_sell),
        sales=tuple(
            SuggestedSale(SymbolId(s.symbol_id), s.shares, Money(s.limit_price, EUR))
            for s in row.sales
        ),
        skipped=tuple(SkippedEtf(SymbolId(s.symbol_id), SkipReason(s.reason)) for s in row.skips),
        nothing_to_sell=None
        if row.nothing_to_sell is None
        else NothingToSellReason(row.nothing_to_sell),
    )


def _snapshot(row: PlanSnapshotRow) -> PlanSnapshot:
    plan = Plan(
        today=row.plan_date,
        target=Money(row.target, EUR),
        portfolio_score=row.portfolio_score,
        portfolio_label=None
        if row.portfolio_label is None
        else ValuationLabel(row.portfolio_label),
        multiplier=row.multiplier,
        months=tuple(_month(m) for m in row.months),
    )
    return PlanSnapshot(
        row.id, row.created_at, PlanTrigger(row.trigger), row.inputs_fingerprint, plan
    )


def _latest_first(year: int) -> Any:
    return (
        select(PlanSnapshotRow)
        .where(PlanSnapshotRow.year == year)
        .order_by(PlanSnapshotRow.created_at.desc(), PlanSnapshotRow.id.desc())
    )


_PLAN_LOCK_KEY = 0x57_44_50  # "WDP": withdrawal plan


class SqlPlanSnapshotRepository:
    """`PlanSnapshotRepository` and `PlanSnapshotReader`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def lock_year(self, year: int) -> None:
        # Two-key form: the first key names withdrawal plans, the second is the year.
        await self._session.execute(select(func.pg_advisory_xact_lock(_PLAN_LOCK_KEY, year)))

    async def latest_fingerprint(self, year: int) -> str | None:
        query = (
            select(PlanSnapshotRow.inputs_fingerprint)
            .where(PlanSnapshotRow.year == year)
            .order_by(PlanSnapshotRow.created_at.desc(), PlanSnapshotRow.id.desc())
            .limit(1)
        )
        return (await self._session.execute(query)).scalar_one_or_none()

    async def latest_plan_month(self, year: int) -> str | None:
        query = (
            select(PlanSnapshotRow.plan_date)
            .where(PlanSnapshotRow.year == year)
            .order_by(PlanSnapshotRow.created_at.desc(), PlanSnapshotRow.id.desc())
            .limit(1)
        )
        plan_date = (await self._session.execute(query)).scalar_one_or_none()
        return None if plan_date is None else f"{plan_date:%Y-%m}"

    async def add(self, snapshot: PlanSnapshot) -> None:
        sid = snapshot.snapshot_id
        months = snapshot.plan.months
        sales = [
            {
                "snapshot_id": sid,
                "month": m.month,
                "position": i,
                "symbol_id": s.symbol_id.value,
                "shares": s.shares,
                "limit_price": s.limit_price.amount,
            }
            for m in months
            for i, s in enumerate(m.sales)
        ]
        skips = [
            {
                "snapshot_id": sid,
                "month": m.month,
                "position": i,
                "symbol_id": k.symbol_id.value,
                "reason": k.reason.value,
            }
            for m in months
            for i, k in enumerate(m.skipped)
        ]
        await self._session.execute(insert(PlanSnapshotRow).values(_snapshot_values(snapshot)))
        await self._session.execute(
            insert(PlanMonthRow).values([_month_values(sid, m) for m in months])
        )
        if sales:
            await self._session.execute(insert(PlanSaleRow).values(sales))
        if skips:
            await self._session.execute(insert(PlanSkipRow).values(skips))

    async def latest(self, year: int) -> PlanSnapshot | None:
        query = (
            _latest_first(year)
            .limit(1)
            .options(
                selectinload(PlanSnapshotRow.months).selectinload(PlanMonthRow.sales),
                selectinload(PlanSnapshotRow.months).selectinload(PlanMonthRow.skips),
            )
        )
        row = (await self._session.execute(query)).scalar_one_or_none()
        return None if row is None else _snapshot(row)

    async def history(
        self, year: int, after: tuple[datetime, UUID] | None, limit: int
    ) -> list[PlanSnapshotSummary]:
        query = _latest_first(year).limit(limit)
        if after is not None:
            query = query.where(
                tuple_(PlanSnapshotRow.created_at, PlanSnapshotRow.id) < tuple_(*after)
            )
        rows = (await self._session.execute(query)).scalars().all()
        return [
            PlanSnapshotSummary(
                snapshot_id=r.id,
                created_at=r.created_at,
                trigger=PlanTrigger(r.trigger),
                plan_month=f"{r.plan_date:%Y-%m}",
                target=r.target,
                withdrawn_so_far=r.withdrawn_so_far,
                projected_year_end=r.projected_year_end,
                portfolio_label=r.portfolio_label,
                multiplier=r.multiplier,
            )
            for r in rows
        ]
