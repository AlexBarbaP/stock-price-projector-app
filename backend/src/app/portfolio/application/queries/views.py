"""Result types of the portfolio queries."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from app.portfolio.domain.transaction import TransactionSource, TransactionType
from app.shared_kernel.symbol_id import SymbolId


@dataclass(frozen=True, slots=True)
class TransactionRow:
    """One Transaction as the list shows it; stored values, already at their stored scale."""

    id: UUID
    type: TransactionType
    trade_date: date
    symbol_id: UUID | None
    symbol_name: str | None
    ticker: str | None
    quantity: Decimal | None
    price: Decimal | None
    amount: Decimal
    fees: Decimal
    source: TransactionSource
    external_reference: str | None


@dataclass(frozen=True, slots=True)
class TransactionFilters:
    """Every field narrows the list; `from_date` and `to_date` are inclusive."""

    symbol_id: SymbolId | None = None
    type: TransactionType | None = None
    source: TransactionSource | None = None
    from_date: date | None = None
    to_date: date | None = None


@dataclass(frozen=True, slots=True)
class TransactionPage:
    items: list[TransactionRow]
    next_cursor: str | None
