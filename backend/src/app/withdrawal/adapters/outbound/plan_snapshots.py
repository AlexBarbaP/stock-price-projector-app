"""SQLAlchemy storage of Plan snapshots: one insert per table, loaded with IN-list queries."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, insert, select, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.adapters.outbound.tables import (
    PlanMonthRow,
    PlanNotNeededRow,
    PlanSaleRow,
    PlanSkipRow,
    PlanSnapshotRow,
)
from app.withdrawal.application.ports.outbound.plan_snapshots import PlanSnapshotSummary
from app.withdrawal.domain.plan import (
    EUR,
    NothingToSellReason,
    NotNeededEtf,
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


def _amount(money: Money | None) -> Decimal | None:
    return None if money is None else money.amount


def _label(value: str | None) -> ValuationLabel | None:
    return None if value is None else ValuationLabel(value)


def _label_value(label: ValuationLabel | None) -> str | None:
    return None if label is None else label.value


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
        "prices_as_of": s.prices_as_of,
    }


def _month_values(snapshot_id: UUID, m: PlanMonth) -> dict[str, Any]:
    return {
        "snapshot_id": snapshot_id,
        "month": m.month,
        "kind": m.kind.value,
        "withdrawn": m.withdrawn.amount,
        "amount": _amount(m.amount),
        "still_to_sell": _amount(m.still_to_sell),
        "nothing_to_sell": None if m.nothing_to_sell is None else m.nothing_to_sell.value,
        "withdrawn_dividends": _amount(m.withdrawn_dividends),
        "portfolio_label": _label_value(m.portfolio_label),
        "multiplier": m.multiplier,
        "base_amount": _amount(m.base_amount),
        "still_to_withdraw_at_start": _amount(m.still_to_withdraw_at_start),
        "carried_in": _amount(m.carried_in),
        "opening_amount": _amount(m.opening_amount),
    }


def _sale(row: PlanSaleRow) -> SuggestedSale:
    return SuggestedSale(
        SymbolId(row.symbol_id),
        row.shares,
        Money(row.limit_price, EUR),
        _label(row.label),
        row.score,
        row.previous_shares,
    )


def _not_needed(row: PlanMonthRow) -> tuple[NotNeededEtf, ...] | None:
    """None for a past month and for a planned month stored before spec 14 (no Base amount)."""
    if row.kind == PlanMonthKind.PAST.value or row.base_amount is None:
        return None
    return tuple(
        NotNeededEtf(SymbolId(n.symbol_id), ValuationLabel(n.label), n.score)
        for n in row.not_needed
    )


def _month(row: PlanMonthRow) -> PlanMonth:
    return PlanMonth(
        month=row.month,
        kind=PlanMonthKind(row.kind),
        withdrawn=Money(row.withdrawn, EUR),
        amount=_money(row.amount),
        still_to_sell=_money(row.still_to_sell),
        sales=tuple(_sale(s) for s in row.sales),
        skipped=tuple(
            SkippedEtf(SymbolId(s.symbol_id), SkipReason(s.reason), _label(s.label), s.score)
            for s in row.skips
        ),
        nothing_to_sell=None
        if row.nothing_to_sell is None
        else NothingToSellReason(row.nothing_to_sell),
        withdrawn_dividends=_money(row.withdrawn_dividends),
        portfolio_label=_label(row.portfolio_label),
        multiplier=row.multiplier,
        base_amount=_money(row.base_amount),
        still_to_withdraw_at_start=_money(row.still_to_withdraw_at_start),
        carried_in=_money(row.carried_in),
        not_needed=_not_needed(row),
        opening_amount=_money(row.opening_amount),
    )


def _snapshot(row: PlanSnapshotRow) -> PlanSnapshot:
    plan = Plan(
        today=row.plan_date,
        target=Money(row.target, EUR),
        portfolio_score=row.portfolio_score,
        portfolio_label=_label(row.portfolio_label),
        multiplier=row.multiplier,
        months=tuple(_month(m) for m in row.months),
    )
    return PlanSnapshot(
        row.id,
        row.created_at,
        PlanTrigger(row.trigger),
        row.inputs_fingerprint,
        plan,
        row.prices_as_of,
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

    async def latest_plan_date(self, year: int) -> date | None:
        query = _latest_first(year).with_only_columns(PlanSnapshotRow.plan_date).limit(1)
        return (await self._session.execute(query)).scalar_one_or_none()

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
                "label": _label_value(s.label),
                "score": s.score,
                "previous_shares": s.previous_shares,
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
                "label": _label_value(k.label),
                "score": k.score,
            }
            for m in months
            for i, k in enumerate(m.skipped)
        ]
        not_needed = [
            {
                "snapshot_id": sid,
                "month": m.month,
                "position": i,
                "symbol_id": n.symbol_id.value,
                "label": n.label.value,
                "score": n.score,
            }
            for m in months
            for i, n in enumerate(m.not_needed or ())
        ]
        await self._session.execute(insert(PlanSnapshotRow).values(_snapshot_values(snapshot)))
        await self._session.execute(
            insert(PlanMonthRow).values([_month_values(sid, m) for m in months])
        )
        if sales:
            await self._session.execute(insert(PlanSaleRow).values(sales))
        if skips:
            await self._session.execute(insert(PlanSkipRow).values(skips))
        if not_needed:
            await self._session.execute(insert(PlanNotNeededRow).values(not_needed))

    async def refresh_prices_as_of(self, snapshot_id: UUID, prices_as_of: datetime) -> None:
        await self._session.execute(
            update(PlanSnapshotRow)
            .where(PlanSnapshotRow.id == snapshot_id)
            .values(prices_as_of=prices_as_of)
        )

    async def latest(self, year: int) -> PlanSnapshot | None:
        query = (
            _latest_first(year)
            .limit(1)
            .options(
                selectinload(PlanSnapshotRow.months).selectinload(PlanMonthRow.sales),
                selectinload(PlanSnapshotRow.months).selectinload(PlanMonthRow.skips),
                selectinload(PlanSnapshotRow.months).selectinload(PlanMonthRow.not_needed),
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
