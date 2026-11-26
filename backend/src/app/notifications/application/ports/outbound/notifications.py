"""Outbound port: the store of Notifications."""

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.notifications.domain.notification import Notification


class NotificationRepository(Protocol):
    async def add(self, notification: Notification) -> None: ...

    async def add_new(self, notifications: Sequence[Notification]) -> int:
        """Insert them in one statement, skipping each one whose source event ID or dedup key
        is already stored. The number inserted."""
        ...

    async def exists_for_source_event(self, source_event_id: UUID) -> bool: ...

    async def newest_for_fingerprint(self, fingerprint: str) -> Notification | None:
        """The newest notification for `fingerprint`. Also serializes concurrent reports of the
        same fingerprint until the transaction ends."""
        ...

    async def get(self, notification_id: UUID) -> Notification | None:
        """Loads for update: a concurrent command on the same notification waits."""
        ...

    async def save(self, notification: Notification) -> None:
        """Persist read state and count; the first read time stays and the count never drops."""
        ...

    async def mark_all_read(self, now: datetime) -> int:
        """Set `read_at = now` on every unread notification; the number changed."""
        ...
