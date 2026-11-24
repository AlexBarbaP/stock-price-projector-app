"""Result types of the notifications queries."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class NotificationLinkView(BaseModel, frozen=True):
    screen: str
    id: str | None = None


class NotificationView(BaseModel, frozen=True):
    id: UUID
    kind: str
    severity: str
    title: str
    message: str
    link: NotificationLinkView | None
    created_at: datetime
    read_at: datetime | None
    occurrences: int
