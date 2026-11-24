"""Outbound port: the store of Notifications."""

from typing import Protocol
from uuid import UUID

from app.notifications.domain.notification import Notification


class NotificationRepository(Protocol):
    async def add(self, notification: Notification) -> None: ...

    async def exists_for_source_event(self, source_event_id: UUID) -> bool: ...

    async def newest_for_fingerprint(self, fingerprint: str) -> Notification | None: ...

    async def save(self, notification: Notification) -> None:
        """Persist the changes of a notification that already exists."""
        ...
