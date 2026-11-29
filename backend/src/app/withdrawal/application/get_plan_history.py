"""Query: a Withdrawal year's (default: the current one) Plan snapshots, latest first,
keyset-paginated on (created_at, id), each with its Plan change; and one snapshot by id.

A page reads one snapshot more than it shows: the previous snapshot of its last entry, so the
Plan changes need no read per entry."""

import base64
import binascii
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.shared_kernel.clock import Clock
from app.withdrawal.application.errors import InvalidCursorError, PlanSnapshotNotFoundError
from app.withdrawal.application.owner_today import owner_today
from app.withdrawal.application.ports.outbound.plan_snapshots import PlanSnapshotReader
from app.withdrawal.domain.plan_change import PlanChange, plan_change
from app.withdrawal.domain.plan_snapshot import PlanSnapshot


def encode_cursor(snapshot: PlanSnapshot) -> str:
    raw = f"{snapshot.created_at.isoformat()}|{snapshot.snapshot_id}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def decode_cursor(cursor: str) -> tuple[datetime, UUID]:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode()).decode()
        created_at, _, id_ = raw.partition("|")
        timestamp = datetime.fromisoformat(created_at)
        if timestamp.utcoffset() is None:
            raise ValueError("The cursor timestamp is naive.")
        return timestamp, UUID(id_)
    except (binascii.Error, UnicodeDecodeError, ValueError) as e:
        raise InvalidCursorError from e


@dataclass(frozen=True, slots=True)
class PlanHistoryEntry:
    snapshot: PlanSnapshot
    change: PlanChange


@dataclass(frozen=True, slots=True)
class PlanHistoryPage:
    items: list[PlanHistoryEntry]
    next_cursor: str | None


class GetPlanHistory:
    def __init__(self, snapshots: PlanSnapshotReader, clock: Clock) -> None:
        self._snapshots = snapshots
        self._clock = clock

    async def __call__(
        self, *, cursor: str | None, limit: int, year: int | None = None
    ) -> PlanHistoryPage:
        """Raises `InvalidCursorError` for a cursor this query did not produce."""
        after = None if cursor is None else decode_cursor(cursor)
        year = owner_today(self._clock).year if year is None else year
        rows = await self._snapshots.history(year, after, limit + 1)
        items = [
            PlanHistoryEntry(
                snapshot, plan_change(snapshot, rows[i + 1] if i + 1 < len(rows) else None)
            )
            for i, snapshot in enumerate(rows[:limit])
        ]
        has_more = len(rows) > limit
        return PlanHistoryPage(items, encode_cursor(rows[limit - 1]) if has_more else None)


class GetPlanSnapshot:
    def __init__(self, snapshots: PlanSnapshotReader) -> None:
        self._snapshots = snapshots

    async def __call__(self, snapshot_id: UUID) -> PlanHistoryEntry:
        """Raises `PlanSnapshotNotFoundError` for an unknown id."""
        snapshot = await self._snapshots.find(snapshot_id)
        if snapshot is None:
            raise PlanSnapshotNotFoundError(snapshot_id)
        return PlanHistoryEntry(
            snapshot, plan_change(snapshot, await self._snapshots.previous(snapshot))
        )
