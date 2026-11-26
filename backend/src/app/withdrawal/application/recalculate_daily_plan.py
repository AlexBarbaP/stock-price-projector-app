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

from app.ports.events import EventPublisher
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.withdrawal.application.api import PlanMonthStarted
from app.withdrawal.application.ports.outbound.plan_month_announcements import (
    PlanMonthAnnouncements,
)
from app.withdrawal.application.ports.outbound.plan_snapshots import (
    PlanSnapshotReader,
    PlanSnapshotRepository,
)
from app.withdrawal.application.recalculate_plan import RecalculatePlan
from app.withdrawal.domain.plan_month_announcement import is_new_plan_month
from app.withdrawal.domain.plan_snapshot import PlanTrigger


@dataclass(frozen=True, slots=True)
class RecalculatedDay:
    trading_day: date
    is_latest: bool


def _plan_month(day: date) -> str:
    return f"{day:%Y-%m}"


class RecalculateDailyPlan:
    def __init__(
        self,
        recalculate: RecalculatePlan,
        snapshots: PlanSnapshotRepository,
        reader: PlanSnapshotReader,
        announcements: PlanMonthAnnouncements,
        events: EventPublisher,
        clock: Clock,
        ids: IdGenerator,
    ) -> None:
        self._recalculate = recalculate
        self._snapshots = snapshots
        self._reader = reader
        self._announcements = announcements
        self._events = events
        self._clock = clock
        self._ids = ids

    async def execute(self, days: Sequence[RecalculatedDay]) -> None:
        last_day_of_month: dict[str, date] = {}
        for d in sorted(days, key=lambda d: d.trading_day):
            last_day_of_month[_plan_month(d.trading_day)] = d.trading_day
        for month, day in last_day_of_month.items():
            newest = await self._snapshots.latest_plan_month(day.year)
            if newest is None or newest <= month:
                await self._recalculate.execute(PlanTrigger.DAILY, day=day)
        latest = [d.trading_day for d in days if d.is_latest]
        if latest:
            await self._announce(max(latest))

    async def _announce(self, day: date) -> None:
        month = _plan_month(day)
        snapshot = await self._reader.latest(day.year)
        if snapshot is None or snapshot.plan_month != month:
            return  # no yearly target for the year: nothing to announce yet
        if not is_new_plan_month(await self._announcements.last(), month):
            return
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
            )
        )
