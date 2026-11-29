"""Command: recalculate the Withdrawal plan of the current Withdrawal year and store a snapshot.

Reads the Withdrawal year and settings, the holdings and the year's withdrawals from
`portfolio` and today's 1-month valuations from `valuation` (one batch call each), runs
`plan_withdrawals` and stores a new Plan snapshot, publishing `PlanRecalculated` in the same
unit of work, unless the inputs fingerprint equals the latest snapshot's (Grill Decision 5).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Sequence
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from app.ports.events import EventPublisher
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_money
from app.withdrawal.application.api import PlanRecalculated
from app.withdrawal.application.owner_today import owner_today
from app.withdrawal.application.ports.outbound.plan_snapshots import PlanSnapshotRepository
from app.withdrawal.application.ports.outbound.portfolio_reader import (
    HeldEtf,
    PortfolioReader,
    RecordedWithdrawal,
    WithdrawalKind,
)
from app.withdrawal.application.ports.outbound.repositories import (
    WithdrawalSettingsReader,
    WithdrawalYearReader,
)
from app.withdrawal.application.ports.outbound.valuation_reader import (
    OneMonthValuations,
    ValuationReader,
)
from app.withdrawal.domain.plan import (
    EUR,
    PlanHolding,
    PlanInputs,
    WithdrawnInMonth,
    plan_withdrawals,
)
from app.withdrawal.domain.plan_snapshot import PlanSnapshot, PlanTrigger, TriggeringSale
from app.withdrawal.domain.withdrawal_year import WithdrawalYear


def _withdrawn_by_month(withdrawals: Iterable[RecordedWithdrawal]) -> tuple[WithdrawnInMonth, ...]:
    """Sum per month, rounded to whole cents once; a month whose sells net below zero (fees
    above proceeds) counts as nothing withdrawn."""
    sales: dict[int, Decimal] = {}
    dividends: dict[int, Decimal] = {}
    for w in withdrawals:
        bucket = sales if w.kind is WithdrawalKind.SALE else dividends
        month = w.trade_date.month
        bucket[month] = bucket.get(month, Decimal(0)) + w.net_amount.amount

    def money(amount: Decimal) -> Money:
        return Money(max(round_money(amount), Decimal("0.00")), EUR)

    return tuple(
        WithdrawnInMonth(
            month,
            money(sales.get(month, Decimal(0))),
            money(dividends[month]) if month in dividends else None,
        )
        for month in sorted(sales.keys() | dividends.keys())
    )


def _plan_holdings(
    held: Sequence[HeldEtf], valuations: OneMonthValuations
) -> tuple[PlanHolding, ...]:
    holdings: list[PlanHolding] = []
    for etf in held:
        if etf.shares <= 0:
            continue
        v = valuations.items.get(etf.symbol_id)
        scored = v is not None and v.score is not None and v.label is not None
        holdings.append(
            PlanHolding(
                symbol_id=etf.symbol_id,
                shares=etf.shares,
                value=etf.value,
                score=v.score if scored and v is not None else None,
                label=v.label if scored and v is not None else None,
                high_target=None if v is None else v.high_target,
            )
        )
    return tuple(holdings)


def _prices_as_of(held: Sequence[HeldEtf]) -> datetime | None:
    """Plan prices as of: the oldest Latest price among the held ETFs with a price."""
    stamps = [h.price_as_of for h in held if h.shares > 0 and h.price_as_of is not None]
    return min(stamps, default=None)


def _text(value: Decimal | Money | None) -> str | None:
    if value is None:
        return None
    amount = value.amount if isinstance(value, Money) else value
    return format(amount.normalize(), "f")


def inputs_fingerprint(inputs: PlanInputs) -> str:
    """A SHA-256 over everything the plan depends on: target, dividends flag, scaling,
    thresholds, withdrawals, holdings with their valuations, and the plan month (not the day,
    so the same inputs later in the month give the same fingerprint)."""
    scaling = inputs.scaling
    canonical = {
        "plan_month": f"{inputs.today:%Y-%m}",
        "target": _text(inputs.target),
        "dividends_count": inputs.dividends_count,
        "scaling": [_text(scaling.overpriced), _text(scaling.on_price), _text(scaling.underpriced)],
        "thresholds": [inputs.thresholds.lower, inputs.thresholds.upper],
        "withdrawn": [
            [w.month, _text(w.sales), _text(w.dividends)]
            for w in sorted(inputs.withdrawn, key=lambda w: w.month)
        ],
        "holdings": [
            [
                str(h.symbol_id),
                _text(h.shares),
                _text(h.value),
                h.score,
                h.label,
                _text(h.high_target),
            ]
            for h in sorted(inputs.holdings, key=lambda h: str(h.symbol_id))
        ],
    }
    raw = json.dumps(canonical, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


class RecalculatePlan:
    def __init__(
        self,
        years: WithdrawalYearReader,
        settings: WithdrawalSettingsReader,
        portfolio: PortfolioReader,
        valuations: ValuationReader,
        snapshots: PlanSnapshotRepository,
        events: EventPublisher,
        clock: Clock,
        ids: IdGenerator,
    ) -> None:
        self._years = years
        self._settings = settings
        self._portfolio = portfolio
        self._valuations = valuations
        self._snapshots = snapshots
        self._events = events
        self._clock = clock
        self._ids = ids

    async def execute(
        self,
        trigger: PlanTrigger,
        *,
        sale: TriggeringSale | None = None,
        year: int | None = None,
        day: date | None = None,
        not_before_latest: bool = False,
    ) -> UUID | None:
        """The new snapshot's ID; None when `year` is given and is not the current Withdrawal
        year, when the year has no target, or when the inputs did not change. `day` plans as of
        that trading day (the daily recalculation of a catch-up) instead of today; `sale` is the
        Triggering sale a `sale-recorded` snapshot stores; with
        `not_before_latest` it also returns None when the year's latest snapshot is planned as of
        a later day (read under the lock), so a late event never moves the plan backwards."""
        today = day if day is not None else owner_today(self._clock)
        if year is not None and year != today.year:
            return None
        await self._snapshots.lock_year(today.year)
        if not_before_latest:
            latest_day = await self._snapshots.latest_plan_date(today.year)
            if latest_day is not None and latest_day > today:
                return None
        withdrawal_year = await self._years.get(today.year)  # once, after the lock
        if withdrawal_year is None:
            return None
        held = await self._portfolio.held_etfs()
        inputs = await self._inputs(today, withdrawal_year, held)
        fingerprint = inputs_fingerprint(inputs)
        previous = await self._snapshots.latest(today.year)
        prices_as_of = _prices_as_of(held)
        if previous is not None and fingerprint == previous.inputs_fingerprint:
            await self._confirm_prices(previous, prices_as_of)
            return None
        snapshot = PlanSnapshot(
            snapshot_id=self._ids.new_id(),
            created_at=self._clock.now(),
            trigger=trigger,
            inputs_fingerprint=fingerprint,
            plan=plan_withdrawals(inputs, None if previous is None else previous.plan),
            prices_as_of=prices_as_of,
            sale=sale,
        )
        await self._snapshots.add(snapshot)
        await self._events.publish(PlanRecalculated.of(snapshot, self._ids.new_id()))
        return snapshot.snapshot_id

    async def _confirm_prices(self, latest: PlanSnapshot, prices_as_of: datetime | None) -> None:
        """Equal inputs: the latest plan holds at these prices too, so newer prices move its Plan
        prices as of forward (a close equal to the last one must not read as stale)."""
        if prices_as_of is None:
            return
        if latest.prices_as_of is None or prices_as_of > latest.prices_as_of:
            await self._snapshots.refresh_prices_as_of(latest.snapshot_id, prices_as_of)

    async def _inputs(
        self, today: date, withdrawal_year: WithdrawalYear, held: Sequence[HeldEtf]
    ) -> PlanInputs:
        settings = await self._settings.get()
        withdrawals = await self._portfolio.withdrawals(DateRange(date(today.year, 1, 1), today))
        valuations = await self._valuations.one_month([h.symbol_id for h in held if h.shares > 0])
        return PlanInputs(
            today=today,
            target=withdrawal_year.target,
            withdrawn=_withdrawn_by_month(withdrawals),
            dividends_count=withdrawal_year.dividends_count,
            holdings=_plan_holdings(held, valuations),
            thresholds=valuations.thresholds,
            scaling=settings.scaling,
        )
