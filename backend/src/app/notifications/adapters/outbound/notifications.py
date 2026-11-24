"""SQLAlchemy `NotificationRepository` on the caller's session. Never commits."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.notifications.adapters.outbound.tables import NotificationRow
from app.notifications.domain.notification import (
    LinkScreen,
    Notification,
    NotificationKind,
    NotificationLink,
    Severity,
)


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

    async def newest_for_fingerprint(self, fingerprint: str) -> Notification | None:
        row = (
            await self._session.execute(
                select(NotificationRow)
                .where(NotificationRow.fingerprint == fingerprint)
                .order_by(NotificationRow.created_at.desc(), NotificationRow.id.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if row is None:
            return None
        link = (
            None
            if row.link_screen is None
            else NotificationLink(LinkScreen(row.link_screen), row.link_id)
        )
        return Notification(
            row.id,
            NotificationKind(row.kind),
            Severity(row.severity),
            row.title,
            row.message,
            link,
            row.created_at,
            row.read_at,
            row.source_event_id,
            row.fingerprint,
            row.occurrences,
        )

    async def save(self, notification: Notification) -> None:
        row = await self._session.get(NotificationRow, notification.id)
        if row is None:
            raise LookupError("Notification does not exist.")
        row.read_at = notification.read_at
        row.occurrences = notification.occurrences
        await self._session.flush()

    async def get(self, notification_id: UUID) -> Notification | None:
        row = await self._session.get(NotificationRow, notification_id)
        if row is None:
            return None
        link = None
        if row.link_screen is not None:
            link = NotificationLink(LinkScreen(row.link_screen), row.link_id)
        return Notification(
            id=row.id,
            kind=NotificationKind(row.kind),
            severity=Severity(row.severity),
            title=row.title,
            message=row.message,
            link=link,
            created_at=row.created_at,
            read_at=row.read_at,
            source_event_id=row.source_event_id,
            fingerprint=row.fingerprint,
            occurrences=row.occurrences,
        )

    async def mark_all_read(self, now: datetime) -> int:
        result = await self._session.execute(
            update(NotificationRow).where(NotificationRow.read_at.is_(None)).values(read_at=now)
        )
        return int(getattr(result, "rowcount", 0))
