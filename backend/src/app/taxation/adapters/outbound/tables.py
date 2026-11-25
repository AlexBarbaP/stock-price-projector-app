"""SQLAlchemy tables of the taxation module (schema `taxation`)."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Boolean, Date, Index, Numeric, text
from sqlalchemy.orm import Mapped, mapped_column

from app.taxation.adapters.outbound.database import Base


class HoldingMovementRow(Base):
    __tablename__ = "holding_movement"
    __table_args__ = (Index("holding_movement_trade_date_idx", "trade_date"),)

    transaction_id: Mapped[UUID] = mapped_column(primary_key=True)
    symbol_id: Mapped[UUID] = mapped_column()
    trade_date: Mapped[date] = mapped_column(Date)
    shares_change: Mapped[Decimal] = mapped_column(Numeric(30, 6))
    last_event_id: Mapped[UUID] = mapped_column()
    tombstone: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))


class Box3RatesRow(Base):
    __tablename__ = "box3_rates"

    year: Mapped[int] = mapped_column(primary_key=True)
    deemed_return: Mapped[Decimal] = mapped_column(Numeric(10, 6))
    allowance_per_person: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    rate: Mapped[Decimal] = mapped_column(Numeric(10, 6))
    fiscal_partner: Mapped[bool] = mapped_column(Boolean)
    owners_allocation: Mapped[Decimal] = mapped_column(Numeric(10, 6))
