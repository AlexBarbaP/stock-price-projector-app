"""Outbound port: the last announced Plan month (spec 12, Grill Decision 13)."""

from datetime import datetime
from typing import Protocol
from uuid import UUID


class PlanMonthAnnouncements(Protocol):
    async def last(self) -> str | None:
        """The last announced plan month (`YYYY-MM`), or None when none was announced."""
        ...

    async def record(self, plan_month: str, snapshot_id: UUID, announced_at: datetime) -> None:
        """Store `plan_month` as announced; never moves the stored month backwards."""
        ...
