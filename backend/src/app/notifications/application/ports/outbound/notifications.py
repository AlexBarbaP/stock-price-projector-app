"""Outbound port: the store of Notifications."""

from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.notifications.domain.notification import Notification


class NotificationRepository(Protocol):
    async def add(self, notification: Notification) -> None: ...

    async def exists_for_source_event(self, source_event_id: UUID) -> bool: ...

    async def newest_for_fingerprint(self, fingerprint: str) -> Notification | None: ...

    async def get(self, notification_id: UUID) -> Notification | None: ...

    async def save(self, notification: Notification) -> None:
        """Persist the notification's read state and occurrence count."""
        ...

    async def mark_all_read(self, now: datetime) -> int:
        """Set `read_at = now` on every unread notification; the number changed."""
        ...
