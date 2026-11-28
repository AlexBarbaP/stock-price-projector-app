"""Command: raise an in-app notification, idempotent per source event ID and per dedup key.

The source event ID makes one delivery idempotent; the dedup key makes the effect idempotent
across different events reporting the same fact (a rerun trading day, spec 12).
"""

from collections.abc import Sequence
from dataclasses import dataclass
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


@dataclass(frozen=True, slots=True)
class NotificationRequest:
    kind: NotificationKind
    severity: Severity
    title: str
    message: str
    link: NotificationLink | None = None
    source_event_id: UUID | None = None
    dedup_key: str | None = None
    reference: str | None = None


class RaiseNotification:
    def __init__(self, notifications: NotificationRepository, clock: Clock, ids: IdGenerator):
        self._notifications = notifications
        self._clock = clock
        self._ids = ids

    async def __call__(self, request: NotificationRequest) -> None:
        """Does nothing when a notification for its `source_event_id` or `dedup_key` already
        exists."""
        if request.dedup_key is not None:
            await self.raise_all([request])
            return
        if request.source_event_id is not None and (
            await self._notifications.exists_for_source_event(request.source_event_id)
        ):
            return
        await self._notifications.add(self._new(request))

    async def raise_all(self, requests: Sequence[NotificationRequest]) -> int:
        """Raise several in one statement; each whose source event ID or dedup key exists is
        skipped. The number raised."""
        return await self._notifications.add_new([self._new(r) for r in requests])

    def _new(self, request: NotificationRequest) -> Notification:
        return Notification.raised(
            id=self._ids.new_id(),
            kind=request.kind,
            severity=request.severity,
            title=request.title,
            message=request.message,
            created_at=self._clock.now(),
            link=request.link,
            source_event_id=request.source_event_id,
            dedup_key=request.dedup_key,
            reference=request.reference,
        )
