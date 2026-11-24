"""HoldingValuation: Holdings at their Latest prices, with totals (spec 04, GD 1, 2, 11, 13).

All maths runs on unrounded values; each figure is rounded once, at the end (ADR 0004).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_EVEN, Decimal

from app.portfolio.domain.holding import Holding
from app.portfolio.domain.transaction import EUR
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_money, round_price, round_quantity
from app.shared_kernel.symbol_id import SymbolId

_ZERO = Decimal(0)
_NO_FEES = Money(_ZERO, EUR)
_PERCENT_QUANTUM = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class LatestPrice:
    """A Symbol's Latest price as the valuation needs it: the price and the time it refers to."""

    price: Money
    as_of: datetime


@dataclass(frozen=True, slots=True)
class ValuedHolding:
    """One Holding at its Latest price, rounded for showing."""

    symbol_id: SymbolId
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


@dataclass(frozen=True, slots=True)
class HoldingsTotals:
    """Sums over every Holding, rounded once from the unrounded figures. Fees paid include the
    account fees (fees without a Symbol)."""

    cost_basis: Decimal
    current_value: Decimal
    unrealized_gain: Decimal
    unrealized_gain_pct: Decimal | None
    realized_gain: Decimal
    dividends: Decimal
    fees_paid: Decimal


@dataclass(frozen=True, slots=True)
class ValuedHoldings:
    rows: tuple[ValuedHolding, ...]
    totals: HoldingsTotals
    prices_as_of: datetime | None
    """The oldest `as_of` among the held Symbols' prices."""
    incomplete: bool


@dataclass(frozen=True, slots=True)
class _Valued:
    """Unrounded: the Holding, its current value (None without a price) and the price used."""

    holding: Holding
    value: Decimal | None
    price: LatestPrice | None

    @property
    def held(self) -> bool:
        return self.holding.shares > 0

    @property
    def unrealized(self) -> Decimal | None:
        return None if self.value is None else self.value - self.holding.cost_basis.amount


def _valued(holding: Holding, price: LatestPrice | None) -> _Valued:
    """A closed position (zero shares) is worth zero, with or without a price."""
    if holding.shares == 0:
        return _Valued(holding, _ZERO, price)
    if price is None:
        return _Valued(holding, None, None)
    return _Valued(holding, holding.shares * price.price.amount, price)


def _percent(gain: Decimal | None, basis: Decimal) -> Decimal | None:
    """Gain as a percentage of the cost basis, 2 dp; empty when the basis is zero."""
    if gain is None or basis == 0:
        return None
    return (gain / basis * 100).quantize(_PERCENT_QUANTUM, rounding=ROUND_HALF_EVEN)


def _money(value: Decimal | None) -> Decimal | None:
    return None if value is None else round_money(value)


def _row(v: _Valued) -> ValuedHolding:
    h = v.holding
    return ValuedHolding(
        symbol_id=h.symbol_id,
        shares=round_quantity(h.shares),
        average_cost=round_price(h.average_cost.amount),
        cost_basis=round_money(h.cost_basis.amount),
        current_value=_money(v.value),
        unrealized_gain=_money(v.unrealized),
        unrealized_gain_pct=_percent(v.unrealized, h.cost_basis.amount),
        realized_gain=round_money(h.realized_gain.amount),
        dividends=round_money(h.dividends.amount),
        fees_paid=round_money(h.fees_paid.amount),
        price=None if v.price is None else round_price(v.price.price.amount),
        price_as_of=None if v.price is None else v.price.as_of,
    )


def _sum(values: Iterable[Decimal | None]) -> Decimal:
    return sum((v for v in values if v is not None), _ZERO)


def _totals(valued: Sequence[_Valued], account_fees: Money) -> HoldingsTotals:
    """Current value and unrealized gain (and its percentage) cover the Holdings that have a
    value; every other figure covers them all."""
    with_value = [v for v in valued if v.value is not None]
    unrealized = _sum(v.unrealized for v in with_value)
    return HoldingsTotals(
        cost_basis=round_money(_sum(v.holding.cost_basis.amount for v in valued)),
        current_value=round_money(_sum(v.value for v in with_value)),
        unrealized_gain=round_money(unrealized),
        unrealized_gain_pct=_percent(
            unrealized, _sum(v.holding.cost_basis.amount for v in with_value)
        ),
        realized_gain=round_money(_sum(v.holding.realized_gain.amount for v in valued)),
        dividends=round_money(_sum(v.holding.dividends.amount for v in valued)),
        fees_paid=round_money(
            _sum(v.holding.fees_paid.amount for v in valued) + account_fees.amount
        ),
    )


class HoldingValuation:
    """Domain service: values Holdings at their Latest prices (pure, no I/O)."""

    @staticmethod
    def value(
        holdings: Sequence[Holding],
        prices: Mapping[SymbolId, LatestPrice],
        account_fees: Money = _NO_FEES,
    ) -> ValuedHoldings:
        """`account_fees` (fees without a Symbol) count in the totals' fees paid only."""
        valued = [_valued(h, prices.get(h.symbol_id)) for h in holdings]
        as_ofs = [v.price.as_of for v in valued if v.held and v.price is not None]
        return ValuedHoldings(
            rows=tuple(_row(v) for v in valued),
            totals=_totals(valued, account_fees),
            prices_as_of=min(as_ofs) if as_ofs else None,
            incomplete=any(v.value is None for v in valued),
        )
