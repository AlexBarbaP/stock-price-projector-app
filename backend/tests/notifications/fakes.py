"""In-memory fake of the notifications outbound port (seam 2).

Like a database, it hands out copies: a change reaches the store only through `save`.
"""

from datetime import datetime
from uuid import UUID

from app.notifications.domain.notification import Notification


def _copy(n: Notification) -> Notification:
    return Notification(
        n.id,
        n.kind,
        n.severity,
        n.title,
        n.message,
        n.link,
        n.created_at,
        n.read_at,
        n.source_event_id,
        n.fingerprint,
        n.occurrences,
    )


class InMemoryNotifications:
    """Fake `NotificationRepository`."""

    def __init__(self) -> None:
        self._stored: dict[UUID, Notification] = {}

    @property
    def notifications(self) -> list[Notification]:
        """Copies of what is stored, oldest first."""
        return [_copy(n) for n in self._stored.values()]

    async def add(self, notification: Notification) -> None:
        self._stored[notification.id] = _copy(notification)

    async def exists_for_source_event(self, source_event_id: UUID) -> bool:
        return any(n.source_event_id == source_event_id for n in self._stored.values())

    async def newest_for_fingerprint(self, fingerprint: str) -> Notification | None:
        matching = [n for n in self._stored.values() if n.fingerprint == fingerprint]
        newest = max(matching, key=lambda n: (n.created_at, n.id), default=None)
        return None if newest is None else _copy(newest)

    async def get(self, notification_id: UUID) -> Notification | None:
        found = self._stored.get(notification_id)
        return None if found is None else _copy(found)

    async def save(self, notification: Notification) -> None:
        if notification.id not in self._stored:
            raise LookupError("Notification does not exist.")
        self._stored[notification.id] = _copy(notification)

    async def mark_all_read(self, now: datetime) -> int:
        unread = [n for n in self._stored.values() if n.read_at is None]
        for n in unread:
            n.mark_read(now)
        return len(unread)
