"""Query: how many notifications are unread."""

from app.notifications.application.ports.outbound.notification_reader import NotificationReader


class UnreadCount:
    def __init__(self, reader: NotificationReader) -> None:
        self._reader = reader

    async def __call__(self) -> int:
        return await self._reader.unread_count()
