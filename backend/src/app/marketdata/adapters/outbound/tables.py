"""SQLAlchemy tables of the marketdata module (schema `marketdata`)."""

from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Index,
    Integer,
    Numeric,
    Text,
    Time,
    UniqueConstraint,
)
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


class PriceDailyRow(Base):
    """One Adjusted close per Symbol and day, and its Quoted close where known. No foreign key:
    the Symbol is referenced by ID."""

    __tablename__ = "price_daily"

    symbol_id: Mapped[UUID] = mapped_column(primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    adjusted_close: Mapped[Decimal] = mapped_column(Numeric(18, 4))
    quoted_close: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))


class QuotedFillAttemptRow(Base):
    """The newest day a Quoted-close re-fetch covered for a Symbol: a day without a Quoted close
    up to it is one the provider could not give, so it is not asked for again (ADR 0055). No
    foreign key: the Symbol is referenced by ID."""

    __tablename__ = "quoted_fill_attempt"

    symbol_id: Mapped[UUID] = mapped_column(primary_key=True)
    through_day: Mapped[date] = mapped_column(Date)


class QuoteRow(Base):
    """A Symbol's latest delayed quote. No foreign key: the Symbol is referenced by ID."""

    __tablename__ = "quote"

    symbol_id: Mapped[UUID] = mapped_column(primary_key=True)
    price: Mapped[Decimal] = mapped_column(Numeric(18, 4))
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class MarketDataSettingsRow(Base):
    """The single settings row (`id` is always true)."""

    __tablename__ = "market_data_settings"
    __table_args__ = (
        CheckConstraint("id", name="market_data_settings_single_row"),
        CheckConstraint(
            "min_quote_interval_minutes BETWEEN 1 AND 1440",
            name="market_data_settings_interval_range",
        ),
    )

    id: Mapped[bool] = mapped_column(primary_key=True, default=True)
    min_quote_interval_minutes: Mapped[int] = mapped_column(Integer)
    job_time: Mapped[time] = mapped_column(Time)


class JobRunRow(Base):
    """One finished run of the daily price job for one trading day. Counts only, no prices."""

    __tablename__ = "job_run"
    __table_args__ = (
        UniqueConstraint("job", "trading_day", name="job_run_job_day_key"),
        CheckConstraint("status IN ('succeeded', 'failed')", name="job_run_status_known"),
        Index("job_run_status_day", "status", "trading_day"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    job: Mapped[str] = mapped_column(Text)
    trading_day: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    symbols_updated: Mapped[int] = mapped_column(Integer)
    symbols_failed: Mapped[int] = mapped_column(Integer)
    provider_calls: Mapped[int] = mapped_column(Integer)


class RequestBudgetRow(Base):
    """Provider calls made on one Europe/Amsterdam day."""

    __tablename__ = "request_budget"
    __table_args__ = (
        CheckConstraint("calls_used >= 0", name="request_budget_calls_used_not_negative"),
    )

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    calls_used: Mapped[int] = mapped_column(Integer)
