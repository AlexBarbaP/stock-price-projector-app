"""Published application interface of the portfolio module, and its events.

Other modules may import only this file. Replace the placeholder with the module's
use-case facade as use cases land.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import ClassVar, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.portfolio.application.errors import (
    ConcurrentChangeError,
    DuplicateTransactionError,
    SymbolNotTrackedError,
)
from app.portfolio.application.queries.views import HoldingRow, HoldingsView
from app.portfolio.domain.errors import InvalidTransactionError, NegativeHoldingError
from app.portfolio.domain.transaction import Transaction, TransactionSource, TransactionType
from app.portfolio.domain.valuation import HoldingsTotals
from app.ports.events import DomainEvent
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.symbol_id import SymbolId

__all__ = [
    "CashFlow",
    "ConcurrentChangeError",
    "DuplicateTransactionError",
    "HoldingRow",
    "HoldingsTotals",
    "HoldingsView",
    "ImportedTransaction",
    "InvalidTransactionError",
    "NegativeHoldingError",
    "PortfolioApi",
    "RecordSell",
    "SymbolNotTrackedError",
    "TransactionDeleted",
    "TransactionEdited",
    "TransactionRecorded",
    "TransactionRecordedResult",
    "TransactionSnapshot",
    "TransactionType",
    "TransactionsImported",
]


@dataclass(frozen=True, slots=True)
class RecordSell:
    """A manual sell as entered; the amount is quantity x price, rounded by the use case."""

    symbol_id: SymbolId
    trade_date: date
    quantity: Decimal
    price: Decimal
    """Per share, euro."""
    fees: Decimal


@dataclass(frozen=True, slots=True)
class TransactionRecordedResult:
    transaction_id: UUID


@dataclass(frozen=True, slots=True)
class CashFlow:
    """One Transaction as money moving in or out, euro, at stored scale (money 2 dp).

    `gross_amount` is quantity x price (or the amount for a dividend or fee); `net_amount` is
    signed: buy -(gross + fees), sell +(gross - fees), dividend +amount, fee -amount."""

    transaction_id: UUID
    trade_date: date
    type: TransactionType
    symbol_id: SymbolId | None
    quantity: Decimal | None
    price: Decimal | None
    """Per share, euro (4 dp), of a buy or sell; None for a dividend or fee."""
    gross_amount: Decimal
    fees: Decimal
    net_amount: Decimal


class PortfolioApi(Protocol):
    """The portfolio module's published interface."""

    async def holdings(self) -> HoldingsView:
        """Every Holding and the totals at the Latest prices, as `GET /holdings` serves them."""
        ...

    async def record_sell(self, command: RecordSell) -> TransactionRecordedResult:
        """Record a manual sell. Raises `NegativeHoldingError` when it oversells,
        `SymbolNotTrackedError`, `InvalidTransactionError` or `ConcurrentChangeError`."""
        ...

    async def symbol_in_use(self, symbol_id: SymbolId) -> bool:
        """True while at least one Transaction references the Symbol."""
        ...

    async def cash_flows(self, period: DateRange | None) -> Sequence[CashFlow]:
        """Every Transaction in the (inclusive) period, or all, sorted by trade date.
        Rows with the same date come in recording order, not the ledger replay order."""
        ...


class TransactionSnapshot(BaseModel):
    """A Transaction as events carry it (Grill Decision 9). Every amount is EUR."""

    model_config = ConfigDict(frozen=True)

    transaction_id: UUID
    type: TransactionType
    symbol_id: UUID | None
    trade_date: date
    quantity: Decimal | None
    price: Decimal | None
    amount: Decimal
    fees: Decimal
    source: TransactionSource

    @classmethod
    def of(cls, tx: Transaction) -> TransactionSnapshot:
        return cls(
            transaction_id=tx.transaction_id,
            type=tx.type,
            symbol_id=None if tx.symbol_id is None else tx.symbol_id.value,
            trade_date=tx.trade_date,
            quantity=tx.quantity,
            price=None if tx.price is None else tx.price.amount,
            amount=tx.amount.amount,
            fees=tx.fees.amount,
            source=tx.source,
        )


class TransactionRecorded(DomainEvent):
    """A Transaction was added to a ledger. The payload is never logged."""

    event_type: ClassVar[str] = "portfolio.TransactionRecorded"
    transaction: TransactionSnapshot


class TransactionEdited(DomainEvent):
    """A Transaction's date, quantity, price, fees or amount changed. Never logged."""

    event_type: ClassVar[str] = "portfolio.TransactionEdited"
    before: TransactionSnapshot
    after: TransactionSnapshot


class TransactionDeleted(DomainEvent):
    """A Transaction was removed from its ledger; the snapshot is what it was. Never logged."""

    event_type: ClassVar[str] = "portfolio.TransactionDeleted"
    transaction: TransactionSnapshot


class ImportedTransaction(BaseModel):
    """One Transaction an Import wrote: what a subscriber needs to keep its own projection
    without reading the `portfolio` schema (Grill Decision 7 of spec 05)."""

    model_config = ConfigDict(frozen=True)

    transaction_id: UUID
    type: TransactionType
    symbol_id: UUID | None
    """None for a fee without a Symbol."""
    trade_date: date
    quantity: Decimal | None
    """Shares of a buy or sell; None for a dividend or fee."""

    @classmethod
    def of(cls, tx: Transaction) -> ImportedTransaction:
        return cls(
            transaction_id=tx.transaction_id,
            type=tx.type,
            symbol_id=None if tx.symbol_id is None else tx.symbol_id.value,
            trade_date=tx.trade_date,
            quantity=tx.quantity,
        )


class TransactionsImported(DomainEvent):
    """A confirmed Import wrote these Transactions, in one unit of work; one event per confirm
    that wrote anything, instead of one `TransactionRecorded` per row. Never logged."""

    event_type: ClassVar[str] = "portfolio.TransactionsImported"
    import_id: UUID
    source: TransactionSource
    transactions: tuple[ImportedTransaction, ...]
