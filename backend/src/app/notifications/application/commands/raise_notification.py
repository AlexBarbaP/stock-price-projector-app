"""Command: raise an in-app notification, idempotent per source event ID."""

from uuid import UUID

from app.notifications.application.ports.outbound.notifications import NotificationRepository
from app.notifications.domain.notification import (
    Notification,
    NotificationKind,
    NotificationLink,
    Severity,
)
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock


class RaiseNotification:
    def __init__(self, notifications: NotificationRepository, clock: Clock, ids: IdGenerator):
        self._notifications = notifications
        self._clock = clock
        self._ids = ids

    async def __call__(
        self,
        kind: NotificationKind,
        severity: Severity,
        title: str,
        message: str,
        link: NotificationLink | None = None,
        source_event_id: UUID | None = None,
    ) -> None:
        """Does nothing when a notification for `source_event_id` already exists."""
        if source_event_id is not None and await self._notifications.exists_for_source_event(
            source_event_id
        ):
            return
        await self._notifications.add(
            Notification.raised(
                id=self._ids.new_id(),
                kind=kind,
                severity=severity,
                title=title,
                message=message,
                created_at=self._clock.now(),
                link=link,
                source_event_id=source_event_id,
            )
        )
