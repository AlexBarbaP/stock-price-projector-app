"""Result types of the notifications queries."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.notifications.domain.notification import LinkScreen, NotificationKind, Severity


class NotificationLinkView(BaseModel, frozen=True):
    screen: LinkScreen
    id: str | None = None


class NotificationView(BaseModel, frozen=True):
    id: UUID
    kind: NotificationKind
    severity: Severity
    title: str
    message: str
    link: NotificationLinkView | None
    created_at: datetime
    read_at: datetime | None
    occurrences: int
    reference: str | None = None
