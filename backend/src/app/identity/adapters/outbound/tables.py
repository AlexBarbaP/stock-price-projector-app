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
