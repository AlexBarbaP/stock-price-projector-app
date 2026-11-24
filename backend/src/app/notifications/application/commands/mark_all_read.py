"""Command: mark every unread notification read, in one set-based update (Grill Decision 14)."""

from app.notifications.application.ports.outbound.notifications import NotificationRepository
from app.shared_kernel.clock import Clock


class MarkAllRead:
    def __init__(self, notifications: NotificationRepository, clock: Clock) -> None:
        self._notifications = notifications
        self._clock = clock

    async def __call__(self) -> int:
        """The number of notifications marked."""
        return await self._notifications.mark_all_read(self._clock.now())
