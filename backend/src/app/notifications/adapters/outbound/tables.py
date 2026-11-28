"""SQLAlchemy tables of the notifications module (schema `notifications`)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, Index, Integer, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.notifications.adapters.outbound.database import Base


class NotificationRow(Base):
    __tablename__ = "notification"
    __table_args__ = (
        CheckConstraint("occurrences >= 1", name="notification_occurrences_positive"),
        CheckConstraint(
            "link_id IS NULL OR link_screen IS NOT NULL", name="notification_link_id_needs_screen"
        ),
        Index("notification_created_at_id_idx", "created_at", "id"),
        Index(
            "notification_unread_idx",
            "created_at",
            "id",
            postgresql_where=text("read_at IS NULL"),
        ),
        Index(
            "notification_source_event_id_key",
            "source_event_id",
            unique=True,
            postgresql_where=text("source_event_id IS NOT NULL"),
        ),
        Index("notification_fingerprint_created_at_idx", "fingerprint", "created_at"),
        Index(
            "notification_dedup_key_key",
            "dedup_key",
            unique=True,
            postgresql_where=text("dedup_key IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    message: Mapped[str] = mapped_column(Text)
    link_screen: Mapped[str | None] = mapped_column(Text)
    link_id: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_event_id: Mapped[UUID | None] = mapped_column()
    fingerprint: Mapped[str | None] = mapped_column(Text)
    occurrences: Mapped[int] = mapped_column(Integer, server_default="1")
    dedup_key: Mapped[str | None] = mapped_column(Text)
    reference: Mapped[str | None] = mapped_column(Text)
