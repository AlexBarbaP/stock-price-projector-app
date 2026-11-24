"""Published application interface of the portfolio module, and its events.

Other modules may import only this file. Replace the placeholder with the module's
use-case facade as use cases land.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import ClassVar, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.portfolio.domain.transaction import Transaction, TransactionSource, TransactionType
from app.ports.events import DomainEvent
from app.shared_kernel.symbol_id import SymbolId


class PortfolioApi(Protocol):
    """The portfolio module's published interface."""

    async def symbol_in_use(self, symbol_id: SymbolId) -> bool:
        """True while at least one Transaction references the Symbol."""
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
