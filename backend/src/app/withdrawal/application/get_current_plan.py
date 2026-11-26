"""Query: the current Withdrawal year's latest Plan snapshot, computed and stored when the year
has none for the current plan month yet, or `no-target` while the year has no Yearly target."""

from dataclasses import dataclass
from enum import StrEnum

from app.shared_kernel.clock import Clock
from app.withdrawal.application.ports.outbound.plan_snapshots import PlanSnapshotReader
from app.withdrawal.application.ports.outbound.repositories import WithdrawalYearReader
from app.withdrawal.application.recalculate_plan import RecalculatePlan, owner_today
from app.withdrawal.domain.plan_snapshot import PlanSnapshot, PlanTrigger


class PlanStatus(StrEnum):
    OK = "ok"
    NO_TARGET = "no-target"


@dataclass(frozen=True, slots=True)
class CurrentPlan:
    year: int
    status: PlanStatus
    snapshot: PlanSnapshot | None
    """None when the status is `no-target`; also None with `ok` only for a sale recorded while
    no plan could be stored yet (`plan_pending`)."""


class GetCurrentPlan:
    def __init__(
        self,
        years: WithdrawalYearReader,
        snapshots: PlanSnapshotReader,
        recalculate: RecalculatePlan,
        clock: Clock,
    ) -> None:
        self._years = years
        self._snapshots = snapshots
        self._recalculate = recalculate
        self._clock = clock

    async def __call__(self) -> CurrentPlan:
        today = owner_today(self._clock)
        year = today.year
        if await self._years.get(year) is None:
            return CurrentPlan(year, PlanStatus.NO_TARGET, None)
        snapshot = await self._snapshots.latest(year)
        if snapshot is None or snapshot.plan_month != f"{today:%Y-%m}":
            # None yet, or made in an earlier month: never serve last month as the current one.
            await self._recalculate.execute(PlanTrigger.FIRST_VIEW)
            snapshot = await self._snapshots.latest(year)
        if snapshot is None:  # pragma: no cover - a year with a target always gets one
            return CurrentPlan(year, PlanStatus.NO_TARGET, None)
        return CurrentPlan(year, PlanStatus.OK, snapshot)
