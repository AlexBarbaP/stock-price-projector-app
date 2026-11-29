"""Outbound ports: storing Plan snapshots and reading them back."""

from datetime import date, datetime
from typing import Protocol
from uuid import UUID

from app.withdrawal.domain.plan_snapshot import PlanSnapshot


class PlanSnapshotRepository(Protocol):
    async def lock_year(self, year: int) -> None:
        """Serialise recalculations of the year until the transaction ends: a second caller
        waits, then reads the first one's committed snapshot."""
        ...

    async def latest(self, year: int) -> PlanSnapshot | None:
        """The year's latest snapshot with all its months (its fingerprint and the earlier plan
        the next one continues from), or None without one."""
        ...

    async def latest_plan_date(self, year: int) -> date | None:
        """The day the year's latest snapshot was planned as of, or None without one."""
        ...

    async def add(self, snapshot: PlanSnapshot) -> None: ...

    async def save_prices_as_of(self, snapshot: PlanSnapshot) -> None:
        """Store the snapshot's Plan prices as of (from `PlanSnapshot.with_prices_confirmed`);
        nothing else of the stored snapshot changes."""
        ...


class PlanSnapshotReader(Protocol):
    async def latest(self, year: int) -> PlanSnapshot | None:
        """The year's latest snapshot with all its months, sales and skips."""
        ...

    async def history(
        self, year: int, after: tuple[datetime, UUID] | None, limit: int
    ) -> list[PlanSnapshot]:
        """Up to `limit` snapshots of the year with all their months, latest first, after the
        keyset; a fixed number of queries whatever the limit."""
        ...

    async def find(self, snapshot_id: UUID) -> PlanSnapshot | None:
        """One snapshot with all its months, or None."""
        ...

    async def previous(self, snapshot: PlanSnapshot) -> PlanSnapshot | None:
        """The snapshot of the same year made just before `snapshot`, or None for its first."""
        ...
