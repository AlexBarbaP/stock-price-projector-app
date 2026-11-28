"""Command: refresh a year's Lifetime snapshot at its saved Yearly target (spec 11, Grill
Decision 15). Runs in withdrawal's own `PlanRecalculated` handler; a what-if target never
reaches it. Only the current year is refreshed: the projection runs on today's holdings, so
a past or future year's target would store a misleading lifetime."""

from app.shared_kernel.clock import Clock
from app.withdrawal.application.owner_today import owner_today
from app.withdrawal.application.ports.outbound.lifetime_snapshots import (
    LifetimeSnapshotRepository,
)
from app.withdrawal.application.ports.outbound.longevity_projector import LongevityProjector
from app.withdrawal.application.ports.outbound.repositories import WithdrawalYearReader
from app.withdrawal.domain.lifetime_snapshot import LifetimeSnapshot


class RefreshLifetimeSnapshot:
    def __init__(
        self,
        years: WithdrawalYearReader,
        project: LongevityProjector,
        snapshots: LifetimeSnapshotRepository,
        clock: Clock,
    ) -> None:
        self._years = years
        self._project = project
        self._snapshots = snapshots
        self._clock = clock

    async def execute(self, year: int) -> None:
        """Nothing is stored for another year than the current one, without a target for the year or
        without enough price history."""
        if year != owner_today(self._clock).year:
            return
        withdrawal_year = await self._years.get(year)
        if withdrawal_year is None:
            return
        projection = await self._project.at(withdrawal_year.target)
        if projection.result is None:
            return
        await self._snapshots.save(
            LifetimeSnapshot(year, withdrawal_year.target, projection.result, self._clock.now())
        )
