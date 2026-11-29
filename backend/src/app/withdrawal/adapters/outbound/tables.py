"""SQLAlchemy tables of the withdrawal module (schema `withdrawal`)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.withdrawal.adapters.outbound.database import Base, relationship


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


class PlanSnapshotRow(Base):
    """One Plan snapshot with its summary; months, sales and skips hang off it."""

    __tablename__ = "plan_snapshot"
    __table_args__ = (
        Index("plan_snapshot_year_created_at", "year", text("created_at DESC"), text("id DESC")),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    year: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    trigger: Mapped[str] = mapped_column(String(40))
    inputs_fingerprint: Mapped[str] = mapped_column(String(64))
    plan_date: Mapped[date] = mapped_column(Date)
    target: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    portfolio_score: Mapped[int | None] = mapped_column(SmallInteger)
    portfolio_label: Mapped[str | None] = mapped_column(String(20))
    multiplier: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    withdrawn_so_far: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    projected_year_end: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    shortfall: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    prices_as_of: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    """Null for a snapshot stored before spec 14 or without a priced holding."""
    # The Triggering sale of a `sale-recorded` snapshot; null otherwise and before spec 14.
    sale_symbol_id: Mapped[UUID | None] = mapped_column()
    sale_shares: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    sale_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))

    months: Mapped[list[PlanMonthRow]] = relationship("PlanMonthRow", order_by="PlanMonthRow.month")


class PlanMonthRow(Base):
    __tablename__ = "plan_month"

    snapshot_id: Mapped[UUID] = mapped_column(
        ForeignKey("withdrawal.plan_snapshot.id", ondelete="CASCADE"), primary_key=True
    )
    month: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    kind: Mapped[str] = mapped_column(String(10))
    withdrawn: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    still_to_sell: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    nothing_to_sell: Mapped[str | None] = mapped_column(String(30))
    # Spec 14: null in a snapshot stored before it.
    withdrawn_dividends: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    portfolio_label: Mapped[str | None] = mapped_column(String(20))
    multiplier: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    base_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    still_to_withdraw_at_start: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    carried_in: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    opening_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))

    sales: Mapped[list[PlanSaleRow]] = relationship("PlanSaleRow", order_by="PlanSaleRow.position")
    skips: Mapped[list[PlanSkipRow]] = relationship("PlanSkipRow", order_by="PlanSkipRow.position")
    not_needed: Mapped[list[PlanNotNeededRow]] = relationship(
        "PlanNotNeededRow", order_by="PlanNotNeededRow.position"
    )


def _month_key(table: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["snapshot_id", "month"],
        ["withdrawal.plan_month.snapshot_id", "withdrawal.plan_month.month"],
        ondelete="CASCADE",
        name=f"{table}_month_fkey",
    )


class PlanSaleRow(Base):
    """A Suggested sale, in the month's sale order."""

    __tablename__ = "plan_sale"
    __table_args__ = (_month_key("plan_sale"),)

    snapshot_id: Mapped[UUID] = mapped_column(primary_key=True)
    month: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    position: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    symbol_id: Mapped[UUID] = mapped_column()
    shares: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    limit_price: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    label: Mapped[str | None] = mapped_column(String(20))
    score: Mapped[int | None] = mapped_column(SmallInteger)
    previous_shares: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))


class PlanSkipRow(Base):
    """A skipped ETF with its Skip reason, in the month's sale order."""

    __tablename__ = "plan_skip"
    __table_args__ = (_month_key("plan_skip"),)

    snapshot_id: Mapped[UUID] = mapped_column(primary_key=True)
    month: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    position: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    symbol_id: Mapped[UUID] = mapped_column()
    reason: Mapped[str] = mapped_column(String(20))
    label: Mapped[str | None] = mapped_column(String(20))
    score: Mapped[int | None] = mapped_column(SmallInteger)


class PlanNotNeededRow(Base):
    """A Not needed ETF with its label and score, in the month's sale order (spec 14)."""

    __tablename__ = "plan_not_needed"
    __table_args__ = (_month_key("plan_not_needed"),)

    snapshot_id: Mapped[UUID] = mapped_column(primary_key=True)
    month: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    position: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    symbol_id: Mapped[UUID] = mapped_column()
    label: Mapped[str] = mapped_column(String(20))
    score: Mapped[int] = mapped_column(SmallInteger)


class LifetimeSnapshotRow(Base):
    """A year's Lifetime snapshot; a lifetime equal to `horizon_months` lasts beyond it."""

    __tablename__ = "lifetime_snapshot"
    __table_args__ = (
        CheckConstraint("target >= 0", name="lifetime_snapshot_target_not_negative"),
        CheckConstraint(
            "0 <= pessimistic_months AND pessimistic_months <= median_months "
            "AND median_months <= horizon_months",
            name="lifetime_snapshot_months_in_order",
        ),
    )

    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    target: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    median_months: Mapped[int] = mapped_column(SmallInteger)
    pessimistic_months: Mapped[int] = mapped_column(SmallInteger)
    horizon_months: Mapped[int] = mapped_column(SmallInteger)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PlanMonthAnnouncementRow(Base):
    """The one row: the last Plan month announced by a "New plan month" event."""

    __tablename__ = "plan_month_announcement"
    __table_args__ = (
        CheckConstraint("id", name="plan_month_announcement_single_row"),
        CheckConstraint(
            "plan_month ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'", name="plan_month_announcement_format"
        ),
    )

    id: Mapped[bool] = mapped_column(Boolean, primary_key=True, server_default=true())
    plan_month: Mapped[str] = mapped_column(String(7))
    snapshot_id: Mapped[UUID] = mapped_column()
    announced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
