"""Command: the daily Plan recalculation and the "New plan month" announcement (spec 12).

Runs on `ValuationsRecalculated` of the daily job. Each trading day of a catch-up is planned as
of that day; the plan reads live valuations, so days of one month give the same inputs
fingerprint and the batch plans once per Plan month, oldest first. A month older than the
year's latest snapshot is skipped, so a late event never moves the plan backwards. Only the
latest day announces, and only when its month is later than the last announced one, so a rerun
day, a redelivery or a settings rerun adds no second announcement.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from app.ports.events import EventPublisher
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.withdrawal.application.api import LimitPriceReached, PlanMonthStarted
from app.withdrawal.application.ports.outbound.closes_on_day import CloseOnDayReader
from app.withdrawal.application.ports.outbound.plan_month_announcements import (
    PlanMonthAnnouncements,
)
from app.withdrawal.application.ports.outbound.plan_snapshots import (
    PlanSnapshotReader,
    PlanSnapshotRepository,
)
from app.withdrawal.application.recalculate_plan import RecalculatePlan
from app.withdrawal.domain.limit_price import limit_hits
from app.withdrawal.domain.plan_month_announcement import is_new_plan_month
from app.withdrawal.domain.plan_snapshot import PlanSnapshot, PlanTrigger


@dataclass(frozen=True, slots=True)
class RecalculatedDay:
    trading_day: date
    is_latest: bool
    job_run_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class DailyPlanResult:
    """What a call did: plan snapshots stored, plan months announced, limit prices reached."""

    plans_stored: int = 0
    months_announced: int = 0
    limits_reached: int = 0


def _plan_month(day: date) -> str:
    return f"{day:%Y-%m}"


class RecalculateDailyPlan:
    def __init__(
        self,
        recalculate: RecalculatePlan,
        snapshots: PlanSnapshotRepository,
        reader: PlanSnapshotReader,
        announcements: PlanMonthAnnouncements,
        closes: CloseOnDayReader,
        events: EventPublisher,
        clock: Clock,
        ids: IdGenerator,
    ) -> None:
        self._recalculate = recalculate
        self._snapshots = snapshots
        self._reader = reader
        self._announcements = announcements
        self._closes = closes
        self._events = events
        self._clock = clock
        self._ids = ids

    async def execute(self, days: Sequence[RecalculatedDay]) -> DailyPlanResult:
        last_day_of_month: dict[str, date] = {}
        stored = 0
        for d in sorted(days, key=lambda d: d.trading_day):
            last_day_of_month[_plan_month(d.trading_day)] = d.trading_day
        for month, day in last_day_of_month.items():
            newest = await self._snapshots.latest_plan_month(day.year)
            if newest is None or newest <= month:
                stored += await self._recalculate.execute(PlanTrigger.DAILY, day=day) is not None
        latest = [d for d in days if d.is_latest]
        announced = limits = 0
        if latest:
            newest_day = max(latest, key=lambda d: d.trading_day)
            day = newest_day.trading_day
            snapshot = await self._reader.latest(day.year)
            if snapshot is not None and snapshot.plan_month == _plan_month(day):
                announced = await self._announce(snapshot, newest_day.job_run_id)
                limits = await self._check_limits(snapshot, day, newest_day.job_run_id)
            # else no yearly target for the year: nothing to announce or check yet
        return DailyPlanResult(stored, announced, limits)

    async def _check_limits(
        self, snapshot: PlanSnapshot, day: date, job_run_id: UUID | None
    ) -> int:
        """The latest day's close against the month's limit prices, in one batch read; the
        number of limit prices reached."""
        sales = snapshot.current_month_sales
        if not sales:
            return 0
        closes = await self._closes.closes_on([s.symbol_id for s in sales], day)
        events = [
            LimitPriceReached(
                event_id=self._ids.new_id(),
                occurred_at=self._clock.now(),
                symbol_id=hit.symbol_id.value,
                plan_month=snapshot.plan_month,
                close=hit.close.amount,
                limit_price=hit.limit_price.amount,
                price_date=day,
                job_run_id=job_run_id,
            )
            for hit in limit_hits(sales, closes)
        ]
        await self._events.publish_all(events)
        return len(events)

    async def _announce(self, snapshot: PlanSnapshot, job_run_id: UUID | None) -> int:
        """1 when the month's start was announced, else 0."""
        month = snapshot.plan_month
        if not is_new_plan_month(await self._announcements.last(), month):
            return 0
        current = snapshot.plan.months[snapshot.plan.today.month - 1]
        amount = current.amount if current.nothing_to_sell is None else None
        await self._announcements.record(month, snapshot.snapshot_id, self._clock.now())
        await self._events.publish(
            PlanMonthStarted(
                event_id=self._ids.new_id(),
                occurred_at=self._clock.now(),
                plan_month=month,
                snapshot_id=snapshot.snapshot_id,
                month_amount=None if amount is None else Decimal(amount.amount),
                job_run_id=job_run_id,
            )
        )
        return 1
