"""SQLAlchemy `NotificationRepository` on the caller's session. Never commits."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy import CursorResult, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.notifications.adapters.outbound.tables import NotificationRow
from app.notifications.domain.notification import (
    LinkScreen,
    Notification,
    NotificationKind,
    NotificationLink,
    Severity,
)


def _columns(notification: Notification) -> dict[str, Any]:
    link = notification.link
    return {
        "id": notification.id,
        "kind": notification.kind.value,
        "severity": notification.severity.value,
        "title": notification.title,
        "message": notification.message,
        "link_screen": None if link is None else link.screen.value,
        "link_id": None if link is None else link.id,
        "created_at": notification.created_at,
        "read_at": notification.read_at,
        "source_event_id": notification.source_event_id,
        "fingerprint": notification.fingerprint,
        "occurrences": notification.occurrences,
        "dedup_key": notification.dedup_key,
        "reference": notification.reference,
    }


class SqlNotificationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, notification: Notification) -> None:
        self._session.add(NotificationRow(**_columns(notification)))
        await self._session.flush()

    async def add_new(self, notifications: Sequence[Notification]) -> int:
        if not notifications:
            return 0
        result = await self._session.execute(
            insert(NotificationRow)
            .values([_columns(n) for n in notifications])
            .on_conflict_do_nothing()
        )
        return max(cast("CursorResult[Any]", result).rowcount, 0)

    async def exists_for_source_event(self, source_event_id: UUID) -> bool:
        found = await self._session.scalar(
            select(NotificationRow.id).where(NotificationRow.source_event_id == source_event_id)
        )
        return found is not None

    async def newest_for_fingerprint(self, fingerprint: str) -> Notification | None:
        # Held until the transaction ends: concurrent reports of one fingerprint run one by one,
        # so a first report is never created twice and no occurrence is lost.
        await self._session.execute(
            select(func.pg_advisory_xact_lock(func.hashtextextended(fingerprint, 0)))
        )
        row = (
            await self._session.execute(
                select(NotificationRow)
                .where(NotificationRow.fingerprint == fingerprint)
                .order_by(NotificationRow.created_at.desc(), NotificationRow.id.desc())
                .limit(1)
                .execution_options(populate_existing=True)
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
            dedup_key=row.dedup_key,
            reference=row.reference,
        )

    async def save(self, notification: Notification) -> None:
        """Guarded writes: the first read time stays and the count never goes down.

        Every caller must load the aggregate under the fingerprint lock (`newest_for_fingerprint`)
        or `get`'s FOR UPDATE, so the count it writes back is current.
        """
        result = await self._session.execute(
            update(NotificationRow)
            .where(NotificationRow.id == notification.id)
            .values(
                read_at=func.coalesce(NotificationRow.read_at, notification.read_at),
                occurrences=func.greatest(NotificationRow.occurrences, notification.occurrences),
            )
            .execution_options(synchronize_session=False)
        )
        if cast("CursorResult[Any]", result).rowcount == 0:
            raise LookupError("Notification does not exist.")

    async def get(self, notification_id: UUID) -> Notification | None:
        # Locked until the transaction ends, so a concurrent command sees this one's result.
        row = await self._session.get(
            NotificationRow, notification_id, with_for_update=True, populate_existing=True
        )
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
            dedup_key=row.dedup_key,
            reference=row.reference,
        )

    async def mark_all_read(self, now: datetime) -> int:
        result = await self._session.execute(
            update(NotificationRow).where(NotificationRow.read_at.is_(None)).values(read_at=now)
        )
        return int(cast("CursorResult[Any]", result).rowcount)
