"""SQLAlchemy tables of the marketdata module (schema `marketdata`)."""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, Date, DateTime, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.marketdata.adapters.outbound.database import Base


class SymbolRow(Base):
    __tablename__ = "symbol"
    __table_args__ = (
        UniqueConstraint("isin", "exchange", "ticker", name="symbol_listing_key"),
        CheckConstraint(
            "backfill_state IN ('pending', 'backfilling', 'complete', 'failed')",
            name="symbol_backfill_state_known",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    isin: Mapped[str] = mapped_column(Text)
    exchange: Mapped[str] = mapped_column(Text)
    ticker: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    currency: Mapped[str] = mapped_column(Text)
    first_trading_date: Mapped[date | None] = mapped_column(Date)
    backfill_state: Mapped[str] = mapped_column(Text)
    backfill_finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
