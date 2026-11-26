"""SQLAlchemy tables of the withdrawal module (schema `withdrawal`)."""

from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Integer, Numeric, true
from sqlalchemy.orm import Mapped, mapped_column

from app.withdrawal.adapters.outbound.database import Base


class WithdrawalYearRow(Base):
    __tablename__ = "withdrawal_year"
    __table_args__ = (CheckConstraint("target >= 0", name="withdrawal_year_target_not_negative"),)

    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    target: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    dividends_count: Mapped[bool] = mapped_column(Boolean)


class WithdrawalSettingsRow(Base):
    """The one settings row, seeded with the defaults by the migration."""

    __tablename__ = "withdrawal_settings"
    __table_args__ = (CheckConstraint("id", name="withdrawal_settings_single_row"),)

    id: Mapped[bool] = mapped_column(Boolean, primary_key=True, server_default=true())
    overpriced: Mapped[Decimal] = mapped_column(Numeric(4, 2))
    on_price: Mapped[Decimal] = mapped_column(Numeric(4, 2))
    underpriced: Mapped[Decimal] = mapped_column(Numeric(4, 2))
