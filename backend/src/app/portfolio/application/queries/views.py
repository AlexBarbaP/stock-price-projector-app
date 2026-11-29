"""Result types of the portfolio queries."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from app.portfolio.domain.transaction import TransactionSource, TransactionType
from app.portfolio.domain.valuation import HoldingsTotals
from app.shared_kernel.symbol_id import SymbolId


@dataclass(frozen=True, slots=True)
class TransactionRow:
    """One Transaction as the list shows it; stored values, already at their stored scale."""

    id: UUID
    type: TransactionType
    trade_date: date
    symbol_id: SymbolId | None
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


@dataclass(frozen=True, slots=True)
class HoldingRow:
    """One Symbol's Holding at its Latest price, rounded for showing (ADR 0004): shares 6 dp,
    average cost and price 4 dp, money 2 dp, percentage 2 dp. Without a price the current
    value, unrealized gain, price, its as-of and data age are `None`. `name` and `isin` are
    `None` only if marketdata no longer knows the Symbol."""

    symbol_id: SymbolId
    name: str | None
    isin: str | None
    shares: Decimal
    average_cost: Decimal
    cost_basis: Decimal
    current_value: Decimal | None
    unrealized_gain: Decimal | None
    unrealized_gain_pct: Decimal | None
    realized_gain: Decimal
    dividends: Decimal
    fees_paid: Decimal
    price: Decimal | None
    price_as_of: datetime | None
    data_age: timedelta | None


@dataclass(frozen=True, slots=True)
class HoldingsView:
    rows: Sequence[HoldingRow]
    totals: HoldingsTotals
    prices_as_of: datetime | None
    """The oldest price as-of among the held Symbols."""
    data_age: timedelta | None
    """The data age of the price at `prices_as_of`; `None` when no held Symbol has a price."""
    incomplete: bool
    """True when a held Symbol has no price yet, so the totals miss its value."""
    held_count: int = 0
    """How many Symbols have shares left; closed positions are not counted."""


@dataclass(frozen=True, slots=True)
class PerformanceRow:
    """One day of the performance series, rounded for showing (ADR 0004): money 2 dp, the
    percentage 2 dp (`None` when Net invested is zero or less)."""

    day: date
    value: Decimal
    net_invested: Decimal
    difference: Decimal
    difference_pct: Decimal | None
    carried_forward: bool
    """The value uses a close carried forward from an earlier day."""


@dataclass(frozen=True, slots=True)
class PerformanceView:
    points: Sequence[PerformanceRow]
    """One per day from the first Transaction to today; empty for an empty wallet."""
    latest_price_date: date | None
    """The Amsterdam date of the oldest Latest price among the Symbols held today; `None` when
    none is held or none has a price."""
    prices_as_of: datetime | None
    """The as-of of that price."""
    data_age: timedelta | None
    """The data age of that price."""
    missing_prices: Sequence[SymbolId]
    """Held Symbols with no price on at least one day, so those days miss their value."""
