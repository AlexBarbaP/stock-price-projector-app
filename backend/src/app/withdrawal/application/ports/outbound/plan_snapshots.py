"""Outbound ports: storing Plan snapshots and reading them back."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol
from uuid import UUID

from app.withdrawal.domain.plan_snapshot import PlanSnapshot, PlanTrigger


@dataclass(frozen=True, slots=True)
class PlanSnapshotSummary:
    """One row of the plan history (money in EUR, 2 dp)."""

    snapshot_id: UUID
    created_at: datetime
    trigger: PlanTrigger
    plan_month: str
    target: Decimal
    withdrawn_so_far: Decimal
    projected_year_end: Decimal
    portfolio_label: str | None
    multiplier: Decimal | None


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

    async def refresh_prices_as_of(self, snapshot_id: UUID, prices_as_of: datetime) -> None:
        """Move a snapshot's Plan prices as of to newer prices that left its plan unchanged."""
        ...


class PlanSnapshotReader(Protocol):
    async def latest(self, year: int) -> PlanSnapshot | None:
        """The year's latest snapshot with all its months, sales and skips."""
        ...

    async def history(
        self, year: int, after: tuple[datetime, UUID] | None, limit: int
    ) -> list[PlanSnapshotSummary]:
        """Up to `limit` snapshot summaries of the year, latest first, after the keyset."""
        ...
