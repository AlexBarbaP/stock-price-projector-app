"""Outbound ports: storing the Lifetime snapshots and reading them back."""

from typing import Protocol

from app.withdrawal.domain.lifetime_snapshot import LifetimeSnapshot


class LifetimeSnapshotReader(Protocol):
    async def page(self, before_year: int | None, limit: int) -> list[LifetimeSnapshot]:
        """Up to `limit` snapshots, latest year first, of years before `before_year`."""
        ...


class LifetimeSnapshotRepository(Protocol):
    async def save(self, snapshot: LifetimeSnapshot) -> None:
        """Insert or replace the year's snapshot."""
        ...
