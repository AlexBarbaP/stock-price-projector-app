"""SQLAlchemy tables of the portfolio module (schema `portfolio`)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Identity,
    Index,
    Integer,
    Numeric,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.portfolio.adapters.outbound.database import Base

# The ledger key of the account ledger, which has no Symbol.
ACCOUNT_LEDGER_KEY = UUID(int=0)


class LedgerRow(Base):
    """One row per ledger: the version the optimistic check compares and bumps."""

    __tablename__ = "ledger"

    ledger_key: Mapped[UUID] = mapped_column(primary_key=True)
    """The Symbol's ID, or `ACCOUNT_LEDGER_KEY`. No foreign key: a Symbol lives in marketdata."""
    version: Mapped[int] = mapped_column(Integer)


class TransactionTable(Base):
    """One Transaction. Money is NUMERIC at 2 dp, prices 4 dp, quantities 6 dp (ADR 0004)."""

    __tablename__ = "transaction"
    __table_args__ = (
        CheckConstraint(
            "type IN ('buy', 'sell', 'fee', 'dividend')", name="transaction_type_known"
        ),
        CheckConstraint(
            "source IN ('degiro_import', 'ibkr_import', 'manual')", name="transaction_source_known"
        ),
        Index("transaction_symbol_id_trade_date_idx", "symbol_id", "trade_date"),
        Index("transaction_trade_date_idx", "trade_date"),
        Index("transaction_ledger_key_idx", "ledger_key"),
        Index(
            "transaction_source_external_reference_key",
            "source",
            "external_reference",
            unique=True,
            postgresql_where=text("external_reference IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    ledger_key: Mapped[UUID] = mapped_column()
    recorded_seq: Mapped[int] = mapped_column(Identity(always=True), unique=True)
    """Recording order, the last tie-break of the replay order (Grill Decision 7)."""
    type: Mapped[str] = mapped_column(Text)
    trade_date: Mapped[date] = mapped_column(Date)
    symbol_id: Mapped[UUID | None] = mapped_column()
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(30, 6))
    price: Mapped[Decimal | None] = mapped_column(Numeric(30, 4))
    amount: Mapped[Decimal] = mapped_column(Numeric(30, 2))
    fees: Mapped[Decimal] = mapped_column(Numeric(30, 2))
    source: Mapped[str] = mapped_column(Text)
    external_reference: Mapped[str | None] = mapped_column(Text)
    recorded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    """When the Transaction was recorded (Clock port); NULL for rows recorded before spec 14.
    An edit keeps it."""


class ImportTable(Base):
    """One Import between preview and confirm. The parsed rows are JSONB with every decimal as a
    string; the uploaded file is never stored."""

    __tablename__ = "import"
    __table_args__ = (Index("import_expires_at_idx", "expires_at"),)

    id: Mapped[UUID] = mapped_column(primary_key=True)
    format: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    rows: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    ignored: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    errors: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)


class ProductMappingTable(Base):
    """A remembered Product match. No foreign key: the Symbol lives in marketdata's schema."""

    __tablename__ = "product_mapping"

    source: Mapped[str] = mapped_column(Text, primary_key=True)
    isin: Mapped[str] = mapped_column(Text, primary_key=True)
    exchange_code: Mapped[str] = mapped_column(Text, primary_key=True)
    symbol_id: Mapped[UUID] = mapped_column()
