"""Query: the Lifetime snapshots, latest year first, keyset-paginated on the year."""

import base64
import binascii
from dataclasses import dataclass

from app.withdrawal.application.errors import InvalidCursorError
from app.withdrawal.application.lifetime_snapshot_view import LifetimeSnapshotView
from app.withdrawal.application.ports.outbound.lifetime_snapshots import LifetimeSnapshotReader


def encode_cursor(year: int) -> str:
    return base64.urlsafe_b64encode(f"year:{year}".encode()).decode()


def decode_cursor(cursor: str) -> int:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode()).decode()
        prefix, _, year = raw.partition(":")
        if prefix != "year" or not year.isdigit():
            raise ValueError("not a Lifetime snapshot cursor")
        return int(year)
    except (binascii.Error, UnicodeDecodeError, ValueError) as e:
        raise InvalidCursorError from e


@dataclass(frozen=True, slots=True)
class LifetimeSnapshotPage:
    items: list[LifetimeSnapshotView]
    next_cursor: str | None


class GetLifetimeSnapshots:
    def __init__(self, snapshots: LifetimeSnapshotReader) -> None:
        self._snapshots = snapshots

    async def __call__(self, *, cursor: str | None, limit: int) -> LifetimeSnapshotPage:
        """Raises `InvalidCursorError` for a cursor this query did not produce."""
        before = None if cursor is None else decode_cursor(cursor)
        rows = await self._snapshots.page(before, limit + 1)
        items = rows[:limit]
        has_more = len(rows) > limit
        return LifetimeSnapshotPage(items, encode_cursor(items[-1].year) if has_more else None)
