"""Query: a page of notifications, newest first, keyset-paginated on (created_at, id)."""

import base64
import binascii
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.notifications.application.errors import InvalidCursorError
from app.notifications.application.ports.outbound.notification_reader import NotificationReader
from app.notifications.application.queries.views import NotificationView


def encode_cursor(view: NotificationView) -> str:
    raw = f"{view.created_at.isoformat()}|{view.id}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def decode_cursor(cursor: str) -> tuple[datetime, UUID]:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode()).decode()
        created_at, _, id_ = raw.partition("|")
        timestamp = datetime.fromisoformat(created_at)
        if timestamp.utcoffset() is None:
            raise ValueError("The cursor timestamp is naive.")
        return timestamp, UUID(id_)
    except (binascii.Error, ValueError) as e:
        raise InvalidCursorError from e


@dataclass(frozen=True)
class NotificationPage:
    items: list[NotificationView]
    next_cursor: str | None


class ListNotifications:
    def __init__(self, reader: NotificationReader) -> None:
        self._reader = reader

    async def __call__(
        self, *, unread_only: bool, cursor: str | None, limit: int
    ) -> NotificationPage:
        after = None if cursor is None else decode_cursor(cursor)
        rows = await self._reader.page(unread_only=unread_only, after=after, limit=limit + 1)
        items = rows[:limit]
        has_more = len(rows) > limit
        return NotificationPage(items, encode_cursor(items[-1]) if has_more else None)
