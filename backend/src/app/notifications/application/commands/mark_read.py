"""Command: mark one notification read. Idempotent."""

from uuid import UUID

from app.notifications.application.errors import NotificationNotFoundError
from app.notifications.application.ports.outbound.notifications import NotificationRepository
from app.shared_kernel.clock import Clock


class MarkRead:
    def __init__(self, notifications: NotificationRepository, clock: Clock) -> None:
        self._notifications = notifications
        self._clock = clock

    async def __call__(self, notification_id: UUID) -> None:
        notification = await self._notifications.get(notification_id)
        if notification is None:
            raise NotificationNotFoundError
        notification.mark_read(self._clock.now())
        await self._notifications.save(notification)
