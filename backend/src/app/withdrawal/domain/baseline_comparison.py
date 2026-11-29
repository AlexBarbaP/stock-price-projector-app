"""The pure Baseline comparison function `baseline_comparison` (spec 11, Grill Decisions 2 and
9-12).

No I/O, no clock, no other module: the use case passes the year, the year's sales (gross
amounts, fees excluded), each symbol's First trading-day close per month and today's
(Europe/Amsterdam) date. Dividends never enter. Values come back unrounded; the boundary
rounds them (ADR 0004).

For each symbol `s` with actual total `T_s` over the comparison range of `M` months, the
baseline sells `T_s / M` euros each month at that month's First trading-day close. Its
average price is `T_s` over the shares it would have sold; its proceeds are the owner's
actual shares at that average. A month without a close is left out for that symbol (its
`T_s` is spread over the other months) and flagged.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.shared_kernel.currency import Currency
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId

DECEMBER = 12
EUR = Currency("EUR")
_HUNDRED = Decimal(100)


def _check_eur(*amounts: Money) -> None:
    for amount in amounts:
        if amount.currency != EUR:
            raise InvalidValueError(f"expected {EUR}, got {amount.currency}")


@dataclass(frozen=True, slots=True)
class SaleInYear:
    """One recorded sell: its trade date, Symbol, quantity and gross amount (quantity x
    price, fees excluded)."""

    day: date
    symbol_id: SymbolId
    quantity: Decimal
    gross_amount: Money

    def __post_init__(self) -> None:
        _check_eur(self.gross_amount)
        if not self.quantity.is_finite() or self.quantity <= 0:
            raise InvalidValueError("a sale has quantity > 0")
        if self.gross_amount.amount <= 0:
            raise InvalidValueError("a sale has a gross amount > 0")


@dataclass(frozen=True, slots=True)
class BaselineMonth:
    """One month of a symbol's baseline: the First trading-day close, the euros the baseline
    sells and the shares that buys back (`amount / close`, unrounded)."""

    month: int
    close: Money
    amount: Money

    @property
    def shares(self) -> Decimal:
        return self.amount.amount / self.close.amount


@dataclass(frozen=True, slots=True)
class SymbolBaseline:
    """One symbol's actual sales in the year against its equal-monthly baseline.

    The baseline figures are None when the symbol has no close in any month of the range.
    """

    symbol_id: SymbolId
    shares_sold: Decimal
    actual_proceeds: Money
    baseline_months: tuple[BaselineMonth, ...]
    missing_months: tuple[int, ...]
    """Months of the range without a First trading-day close for this symbol (flagged)."""

    @property
    def actual_average_price(self) -> Money:
        return Money(self.actual_proceeds.amount / self.shares_sold, EUR)

    @property
    def baseline_shares(self) -> Decimal | None:
        if not self.baseline_months:
            return None
        return sum((m.shares for m in self.baseline_months), Decimal(0))

    @property
    def baseline_average_price(self) -> Money | None:
        shares = self.baseline_shares
        if shares is None:
            return None
        return Money(self.actual_proceeds.amount / shares, EUR)

    @property
    def baseline_proceeds(self) -> Money | None:
        average = self.baseline_average_price
        return None if average is None else average * self.shares_sold

    @property
    def difference(self) -> Money | None:
        """Actual minus baseline proceeds; positive when the owner's timing beat it."""
        baseline = self.baseline_proceeds
        return None if baseline is None else self.actual_proceeds - baseline

    @property
    def difference_percent(self) -> Decimal | None:
        """The difference as a percentage of the baseline proceeds."""
        return _percent(self.difference, self.baseline_proceeds)


def _percent(difference: Money | None, baseline: Money | None) -> Decimal | None:
    if difference is None or baseline is None or baseline.amount == 0:
        return None
    return difference.amount / baseline.amount * _HUNDRED


@dataclass(frozen=True, slots=True)
class BaselineComparison:
    """A year's Baseline comparison over its comparison range (`first_month`..`last_month`).

    The totals sum proceeds over the symbols that have a baseline; average prices are per
    symbol only.
    """

    year: int
    first_month: int
    last_month: int
    symbols: tuple[SymbolBaseline, ...]

    @property
    def _compared(self) -> tuple[SymbolBaseline, ...]:
        return tuple(s for s in self.symbols if s.baseline_months)

    @property
    def has_comparison(self) -> bool:
        """False for a year with sales but no compared symbol (No comparison): its totals mean
        nothing, so they are not shown as 0."""
        return bool(self._compared)

    @property
    def actual_proceeds(self) -> Money:
        return sum((s.actual_proceeds for s in self._compared), Money.zero(EUR))

    @property
    def baseline_proceeds(self) -> Money:
        return sum(
            (s.baseline_proceeds for s in self._compared if s.baseline_proceeds is not None),
            Money.zero(EUR),
        )

    @property
    def difference(self) -> Money:
        return self.actual_proceeds - self.baseline_proceeds

    @property
    def difference_percent(self) -> Decimal | None:
        return _percent(self.difference, self.baseline_proceeds)


def baseline_comparison(
    year: int,
    sales: Iterable[SaleInYear],
    first_closes: Mapping[SymbolId, Mapping[int, Money]],
    *,
    today: date,
) -> BaselineComparison | None:
    """Compare the year's sales with the equal-monthly baseline; None for a year without sales.

    `first_closes` maps each symbol to its First trading-day close per month (1-12); months
    outside the comparison range are ignored. The range runs from the first month with a sale
    to December, or to today's month for the current year.
    """
    by_symbol = _sales_by_symbol(year, sales, today)
    if not by_symbol:
        return None
    first_month = min(s.day.month for symbol_sales in by_symbol.values() for s in symbol_sales)
    last_month = today.month if year == today.year else DECEMBER
    months = range(first_month, last_month + 1)
    symbols = tuple(
        _symbol_baseline(symbol, by_symbol[symbol], first_closes.get(symbol, {}), months)
        for symbol in sorted(by_symbol, key=str)
    )
    return BaselineComparison(year, first_month, last_month, symbols)


def _sales_by_symbol(
    year: int, sales: Iterable[SaleInYear], today: date
) -> dict[SymbolId, list[SaleInYear]]:
    grouped: defaultdict[SymbolId, list[SaleInYear]] = defaultdict(list)
    for sale in sales:
        if sale.day.year != year:
            raise InvalidValueError(f"a sale on {sale.day} is not in {year}")
        if sale.day > today:
            raise InvalidValueError(f"a sale on {sale.day} lies after today")
        grouped[sale.symbol_id].append(sale)
    return grouped


def _symbol_baseline(
    symbol: SymbolId,
    sales: Sequence[SaleInYear],
    closes: Mapping[int, Money],
    months: range,
) -> SymbolBaseline:
    total = sum((s.gross_amount for s in sales), Money.zero(EUR))
    priced = [m for m in months if m in closes]
    for month in priced:
        _check_eur(closes[month])
        if closes[month].amount <= 0:
            raise InvalidValueError("a First trading-day close is > 0")
    return SymbolBaseline(
        symbol_id=symbol,
        shares_sold=sum((s.quantity for s in sales), Decimal(0)),
        actual_proceeds=total,
        baseline_months=tuple(
            BaselineMonth(m, closes[m], Money(total.amount / len(priced), EUR)) for m in priced
        ),
        missing_months=tuple(m for m in months if m not in closes),
    )
