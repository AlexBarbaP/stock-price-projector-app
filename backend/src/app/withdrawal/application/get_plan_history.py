"""Query: a Withdrawal year's (default: the current one) Plan snapshots, latest first,
keyset-paginated on (created_at, id)."""

import base64
import binascii
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.shared_kernel.clock import Clock
from app.withdrawal.application.errors import InvalidCursorError
from app.withdrawal.application.ports.outbound.plan_snapshots import (
    PlanSnapshotReader,
    PlanSnapshotSummary,
)
from app.withdrawal.application.recalculate_plan import owner_today


def encode_cursor(summary: PlanSnapshotSummary) -> str:
    raw = f"{summary.created_at.isoformat()}|{summary.snapshot_id}"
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
class PlanHistoryPage:
    items: list[PlanSnapshotSummary]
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
        items = rows[:limit]
        has_more = len(rows) > limit
        return PlanHistoryPage(items, encode_cursor(items[-1]) if has_more else None)
