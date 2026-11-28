"""SQLAlchemy `NotificationReader`: read-side projection into `NotificationView`."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.notifications.adapters.outbound.tables import NotificationRow
from app.notifications.application.queries.views import NotificationLinkView, NotificationView
from app.notifications.domain.notification import LinkScreen, NotificationKind, Severity


def _view(row: NotificationRow) -> NotificationView:
    link = None
    if row.link_screen is not None:
        link = NotificationLinkView(screen=LinkScreen(row.link_screen), id=row.link_id)
    return NotificationView(
        id=row.id,
        kind=NotificationKind(row.kind),
        severity=Severity(row.severity),
        title=row.title,
        message=row.message,
        link=link,
        created_at=row.created_at,
        read_at=row.read_at,
        occurrences=row.occurrences,
        reference=row.reference,
    )


class SqlNotificationReader:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def page(
        self, *, unread_only: bool, after: tuple[datetime, UUID] | None, limit: int
    ) -> list[NotificationView]:
        stmt = select(NotificationRow).order_by(
            NotificationRow.created_at.desc(), NotificationRow.id.desc()
        )
        if unread_only:
            stmt = stmt.where(NotificationRow.read_at.is_(None))
        if after is not None:
            stmt = stmt.where(tuple_(NotificationRow.created_at, NotificationRow.id) < after)
        rows = await self._session.scalars(stmt.limit(limit))
        return [_view(row) for row in rows]

    async def unread_count(self) -> int:
        count = await self._session.scalar(
            select(func.count())
            .select_from(NotificationRow)
            .where(NotificationRow.read_at.is_(None))
        )
        return count or 0
