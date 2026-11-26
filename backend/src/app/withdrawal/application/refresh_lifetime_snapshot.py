"""Command: refresh a year's Lifetime snapshot at its saved Yearly target (spec 11, Grill
Decision 15). Runs in withdrawal's own `PlanRecalculated` handler; a what-if target never
reaches it."""

from app.shared_kernel.clock import Clock
from app.withdrawal.application.ports.outbound.lifetime_snapshots import (
    LifetimeSnapshotRepository,
)
from app.withdrawal.application.ports.outbound.repositories import WithdrawalYearReader
from app.withdrawal.application.project_longevity import ProjectLongevity
from app.withdrawal.domain.lifetime_snapshot import LifetimeSnapshot


class RefreshLifetimeSnapshot:
    def __init__(
        self,
        years: WithdrawalYearReader,
        project: ProjectLongevity,
        snapshots: LifetimeSnapshotRepository,
        clock: Clock,
    ) -> None:
        self._years = years
        self._project = project
        self._snapshots = snapshots
        self._clock = clock

    async def execute(self, year: int) -> None:
        """Nothing is stored without a target for the year or without enough price history."""
        withdrawal_year = await self._years.get(year)
        if withdrawal_year is None:
            return
        projection = await self._project.at(withdrawal_year.target)
        if projection.result is None:
            return
        await self._snapshots.save(
            LifetimeSnapshot(year, withdrawal_year.target, projection.result, self._clock.now())
        )
