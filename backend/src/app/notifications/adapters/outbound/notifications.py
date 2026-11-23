"""SQLAlchemy `NotificationRepository` on the caller's session. Never commits."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.notifications.adapters.outbound.tables import NotificationRow
from app.notifications.domain.notification import Notification


class SqlNotificationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, notification: Notification) -> None:
        link = notification.link
        self._session.add(
            NotificationRow(
                id=notification.id,
                kind=notification.kind.value,
                severity=notification.severity.value,
                title=notification.title,
                message=notification.message,
                link_screen=None if link is None else link.screen.value,
                link_id=None if link is None else link.id,
                created_at=notification.created_at,
                read_at=notification.read_at,
                source_event_id=notification.source_event_id,
                fingerprint=notification.fingerprint,
                occurrences=notification.occurrences,
            )
        )
        await self._session.flush()

    async def exists_for_source_event(self, source_event_id: UUID) -> bool:
        found = await self._session.scalar(
            select(NotificationRow.id).where(NotificationRow.source_event_id == source_event_id)
        )
        return found is not None
