"""The Box 3 estimate: the value on 1 January and the Box 3 rule, in one place.

Pure: no I/O, clock or float. Every figure is unrounded; the query rounds once, at the boundary
(ADR 0004). A change in the Box 3 rules (the planned reform) replaces `box3_estimate` only.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.taxation.domain.box3_rates import EUR, Box3Rates

_ZERO = Decimal(0)


@dataclass(frozen=True, slots=True)
class DatedClose:
    """One Quoted close of a Symbol, euro per share, and its day."""

    day: date
    close: Decimal


@dataclass(frozen=True, slots=True)
class SymbolValue:
    """One Symbol's line of the value on 1 January. `price` is the last close on or before
    1 January; `None` when there is none (price missing), and then the line has no value."""

    symbol_id: SymbolId
    shares: Decimal
    price: DatedClose | None

    @property
    def value(self) -> Money | None:
        return None if self.price is None else Money(self.shares * self.price.close, EUR)


@dataclass(frozen=True, slots=True)
class ValueOn1January:
    """Shares held at the start of 1 January times the last close on or before it, per Symbol.
    A Symbol with no price adds nothing to `value` and makes `price_missing` true."""

    day: date
    lines: tuple[SymbolValue, ...]

    @property
    def value(self) -> Money:
        priced = (line.value.amount for line in self.lines if line.value is not None)
        return Money(sum(priced, _ZERO), EUR)

    @property
    def price_missing(self) -> bool:
        return any(line.price is None for line in self.lines)


def value_on_1_january(
    year: int,
    shares: Mapping[SymbolId, Decimal],
    closes: Mapping[SymbolId, Sequence[DatedClose]],
) -> ValueOn1January:
    """`shares` are held from trades dated strictly before 1 January of `year`; the price used
    is each Symbol's last close on or before that day. Lines are ordered by SymbolId."""
    day = date(year, 1, 1)
    lines = tuple(
        SymbolValue(symbol_id, held, _last_close(closes.get(symbol_id, ()), day))
        for symbol_id, held in sorted(shares.items(), key=lambda item: str(item[0].value))
    )
    return ValueOn1January(day, lines)


def _last_close(closes: Sequence[DatedClose], day: date) -> DatedClose | None:
    on_or_before = [c for c in closes if c.day <= day]
    return max(on_or_before, key=lambda c: c.day, default=None)


@dataclass(frozen=True, slots=True)
class Box3Estimate:
    """The Box 3 rule's figures for one year, in EUR, unrounded."""

    household_allowance: Money
    base: Money
    deemed_return_amount: Money
    household_tax: Money
    owners_share: Money


def box3_estimate(value: Money, rates: Box3Rates) -> Box3Estimate:
    """The Box 3 rule (spec 07, Grill Decision 3):

    - household allowance = allowance per person x 2 with a Fiscal partner, x 1 without;
    - Box 3 base = max(0, value on 1 January - household allowance);
    - deemed return amount = base x deemed return;
    - household tax = deemed return amount x rate;
    - owner's share = base x Owner's allocation x deemed return x rate.
    """
    persons = 2 if rates.fiscal_partner else 1
    allowance = rates.allowance_per_person.amount * persons
    base = max(_ZERO, value.amount - allowance)
    deemed_return_amount = base * rates.deemed_return
    household_tax = deemed_return_amount * rates.rate
    owners_share = base * rates.owners_allocation * rates.deemed_return * rates.rate
    return Box3Estimate(
        household_allowance=Money(allowance, EUR),
        base=Money(base, EUR),
        deemed_return_amount=Money(deemed_return_amount, EUR),
        household_tax=Money(household_tax, EUR),
        owners_share=Money(owners_share, EUR),
    )
