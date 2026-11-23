"""SQLAlchemy tables of the identity module (schema `identity`)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, DateTime, Index, Text, UniqueConstraint, true
from sqlalchemy.orm import Mapped, mapped_column

from app.identity.adapters.outbound.database import Base


class AccountRow(Base):
    """The single account. `singleton` is always true and unique: at most one row."""

    __tablename__ = "account"
    __table_args__ = (
        CheckConstraint("singleton", name="account_singleton_true"),
        UniqueConstraint("singleton", name="account_singleton_key"),
        Index("account_normalised_identifier_key", "normalised_identifier", unique=True),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    identifier: Mapped[str] = mapped_column(Text)
    normalised_identifier: Mapped[str] = mapped_column(Text)
    password_hash: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    singleton: Mapped[bool] = mapped_column(Boolean, server_default=true(), default=True)


class SessionRow(Base):
    """A session, keyed by the SHA-256 hash of its token. `account_id` is by ID only."""

    __tablename__ = "session"
    __table_args__ = (Index("session_last_seen_at_idx", "last_seen_at"),)

    token_hash: Mapped[str] = mapped_column(Text, primary_key=True)
    account_id: Mapped[UUID] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
