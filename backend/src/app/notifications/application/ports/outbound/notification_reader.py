"""Outbound port: read-side projection of Notifications (queries never use the repository)."""

from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.notifications.application.queries.views import NotificationView


class NotificationReader(Protocol):
    async def page(
        self, *, unread_only: bool, after: tuple[datetime, UUID] | None, limit: int
    ) -> list[NotificationView]:
        """Newest first by (created_at, id); only rows strictly after `after` in that order."""
        ...

    async def unread_count(self) -> int: ...
