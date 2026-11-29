"""Performance series: Portfolio value against Net invested, one point per day (spec 06).

Pure: no I/O, clock or float. Every figure is unrounded Money in EUR; the query rounds once,
at the boundary (ADR 0004).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.portfolio.domain.transaction import EUR, TransactionType
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId

_ZERO = Decimal(0)
_ONE_DAY = timedelta(days=1)


@dataclass(frozen=True, slots=True)
class DatedTransaction:
    """A Transaction as the series needs it: euro amounts at stored scale. `gross_amount` is
    quantity x price for a buy or sell (the amount of a dividend or fee)."""

    trade_date: date
    type: TransactionType
    symbol_id: SymbolId | None
    quantity: Decimal | None
    gross_amount: Decimal
    fees: Decimal

    def __post_init__(self) -> None:
        if self.type in (TransactionType.BUY, TransactionType.SELL) and self.quantity is None:
            raise InvalidValueError("a buy or sell needs a quantity")

    @property
    def shares_change(self) -> Decimal:
        """Shares a buy adds and a sell removes; nothing for a dividend or fee."""
        match self.type:
            case TransactionType.BUY:
                return self.quantity or _ZERO
            case TransactionType.SELL:
                return -(self.quantity or _ZERO)
            case _:
                return _ZERO

    @property
    def invested_change(self) -> Decimal:
        """Grill Decision 1: a buy adds gross + fees, a sell removes the proceeds after fees
        (gross - fees). Dividends and fees (account-level or not) do not count."""
        match self.type:
            case TransactionType.BUY:
                return self.gross_amount + self.fees
            case TransactionType.SELL:
                return -(self.gross_amount - self.fees)
            case _:
                return _ZERO


@dataclass(frozen=True, slots=True)
class DailyClose:
    """One adjusted close of a Symbol, euro per share."""

    day: date
    close: Decimal


@dataclass(frozen=True, slots=True)
class PerformancePoint:
    """One day of the series, unrounded."""

    day: date
    value: Money
    """Portfolio value: shares held at the end of the day x the price used, summed."""
    net_invested: Money
    carried_forward: bool
    """The value uses a close carried forward from an earlier day for at least one held Symbol
    (a weekend, a holiday, or today without a Latest price)."""

    @property
    def difference(self) -> Money:
        return self.value - self.net_invested

    @property
    def difference_pct(self) -> Decimal | None:
        """The difference as a percentage of Net invested; empty when that is zero or less
        (nothing left invested, so no meaningful base)."""
        if self.net_invested.amount <= 0:
            return None
        return self.difference.amount / self.net_invested.amount * 100


@dataclass(frozen=True, slots=True)
class PerformanceSeries:
    points: tuple[PerformancePoint, ...]
    missing_prices: tuple[SymbolId, ...]
    """Held Symbols that had no price on at least one day (sorted by ID); they added nothing
    to those days' value."""
    held: tuple[SymbolId, ...]
    """Symbols with shares at the end of the last day (sorted by ID)."""


@dataclass(frozen=True, slots=True)
class _Price:
    amount: Decimal
    carried: bool
    """A close of an earlier day than the one it prices."""


class _CarryForward:
    """The last close on or before a day; days must be asked in ascending order."""

    def __init__(self, closes: Sequence[DailyClose]) -> None:
        self._closes = sorted(closes, key=lambda c: c.day)
        self._next = 0
        self._last: DailyClose | None = None

    def on(self, day: date) -> _Price | None:
        while self._next < len(self._closes) and self._closes[self._next].day <= day:
            self._last = self._closes[self._next]
            self._next += 1
        if self._last is None:
            return None
        return _Price(self._last.close, self._last.day < day)


class _Wallet:
    """Shares per Symbol and Net invested, as Transactions are applied day by day."""

    def __init__(self, transactions: Sequence[DatedTransaction]) -> None:
        self._pending = sorted(transactions, key=lambda t: t.trade_date)
        self._next = 0
        self._shares: dict[SymbolId, Decimal] = {}
        self._net_invested = _ZERO

    @property
    def shares(self) -> Mapping[SymbolId, Decimal]:
        return self._shares

    @property
    def net_invested(self) -> Decimal:
        return self._net_invested

    def apply_until(self, day: date) -> None:
        while self._next < len(self._pending) and self._pending[self._next].trade_date <= day:
            tx = self._pending[self._next]
            self._next += 1
            self._net_invested += tx.invested_change
            if tx.symbol_id is not None and tx.shares_change != 0:
                held = self._shares.get(tx.symbol_id, _ZERO)
                self._shares[tx.symbol_id] = held + tx.shares_change


def performance_series(
    transactions: Sequence[DatedTransaction],
    closes: Mapping[SymbolId, Sequence[DailyClose]],
    latest: Mapping[SymbolId, DailyClose],
    today: date,
) -> PerformanceSeries:
    """The daily series from the first Transaction to `today`, both inclusive.

    A past day prices each held Symbol at its last close on or before that day (carry-forward);
    `today` prices it at its Latest price (`latest`: the price and its owner's date), falling
    back to the carried close. A point is carried forward when any held Symbol's price dates
    from an earlier day. Empty when there
    are no Transactions. When the first one is dated after `today` the series is that one day,
    priced at the Latest price, so it agrees with the holdings total."""
    if not transactions:
        return PerformanceSeries((), (), ())
    wallet = _Wallet(transactions)
    cursors = {s: _CarryForward(c) for s, c in closes.items()}
    missing: set[SymbolId] = set()
    points: list[PerformancePoint] = []
    day = min(t.trade_date for t in transactions)
    last = max(today, day)
    while day <= last:
        wallet.apply_until(day)
        prices = {s: c.on(day) for s, c in cursors.items()}
        if day == last:
            prices.update({s: _Price(p.close, p.day < day) for s, p in latest.items()})
        value = _ZERO
        carried = False
        for symbol_id, shares in wallet.shares.items():
            if shares == 0:
                continue
            price = prices.get(symbol_id)
            if price is None:
                missing.add(symbol_id)
            else:
                value += shares * price.amount
                carried = carried or price.carried
        points.append(
            PerformancePoint(day, Money(value, EUR), Money(wallet.net_invested, EUR), carried)
        )
        day += _ONE_DAY
    held = (s for s, shares in wallet.shares.items() if shares != 0)
    return PerformanceSeries(tuple(points), _by_id(missing), _by_id(held))


def _by_id(symbol_ids: Iterable[SymbolId]) -> tuple[SymbolId, ...]:
    return tuple(sorted(symbol_ids, key=lambda s: s.value))
