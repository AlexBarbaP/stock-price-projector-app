"""In-memory fake of the notifications outbound port (seam 2)."""

from datetime import datetime
from uuid import UUID

from app.notifications.domain.notification import Notification


class InMemoryNotifications:
    """Fake `NotificationRepository`."""

    def __init__(self) -> None:
        self.notifications: list[Notification] = []

    async def add(self, notification: Notification) -> None:
        self.notifications.append(notification)

    async def exists_for_source_event(self, source_event_id: UUID) -> bool:
        return any(n.source_event_id == source_event_id for n in self.notifications)

    async def newest_for_fingerprint(self, fingerprint: str) -> Notification | None:
        matching = [n for n in self.notifications if n.fingerprint == fingerprint]
        return max(matching, key=lambda n: n.created_at, default=None)

    async def get(self, notification_id: UUID) -> Notification | None:
        return next((n for n in self.notifications if n.id == notification_id), None)

    async def save(self, notification: Notification) -> None:
        return None

    async def mark_all_read(self, now: datetime) -> int:
        unread = [n for n in self.notifications if n.read_at is None]
        for n in unread:
            n.mark_read(now)
        return len(unread)
