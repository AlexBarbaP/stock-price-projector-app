"""The Next-year preview: the Yearly target spread evenly over the twelve months of a year.

A read-only view, not a Withdrawal plan: no Suggested sales, no Valuation scaling. Pure: the year
and the targets come in, the twelve amounts go out.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_FLOOR, Decimal
from enum import StrEnum

from app.shared_kernel.currency import Currency
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import MONEY_DP, round_money

_EUR = Currency("EUR")
_MONTHS = 12
_CENT = Decimal(1).scaleb(-MONEY_DP)


class NextYearStatus(StrEnum):
    OK = "ok"
    """The year has its own Yearly target."""
    PREFILLED = "prefilled"
    """No target for the year: the year before's target is used."""
    NO_TARGET = "no-target"
    """Neither year has a target: no months."""


@dataclass(frozen=True, slots=True)
class NextYearMonth:
    month: str
    """`YYYY-MM`."""
    amount: Money


@dataclass(frozen=True, slots=True)
class NextYearPreview:
    year: int
    status: NextYearStatus
    target: Money | None
    target_year: int | None
    """The year the target came from; `year - 1` when prefilled."""
    months: tuple[NextYearMonth, ...]
    total: Money
    """The sum of the months, so a reader adds nothing."""


def next_year_preview(
    year: int, target: Money | None, previous_target: Money | None
) -> NextYearPreview:
    """January to November at `round_money(target / 12)`, December takes the rest. A target of
    zero is a target (`ok`, twelve zeros)."""
    if target is not None:
        return _spread(year, NextYearStatus.OK, target, year)
    if previous_target is not None:
        return _spread(year, NextYearStatus.PREFILLED, previous_target, year - 1)
    return NextYearPreview(year, NextYearStatus.NO_TARGET, None, None, (), Money(Decimal(0), _EUR))


def _spread(year: int, status: NextYearStatus, target: Money, target_year: int) -> NextYearPreview:
    amount = target.amount
    each = round_money(amount / _MONTHS)
    if each * (_MONTHS - 1) > amount:
        # Rounding up eleven times would overdraw the target (it happens for 0.07-0.10, 0.18-0.21,
        # 0.31-0.32 and 0.42-0.43 EUR), so the months floor and December takes the rest.
        each = (amount / _MONTHS).quantize(_CENT, rounding=ROUND_FLOOR)
    last = amount - each * (_MONTHS - 1)
    amounts = [each] * (_MONTHS - 1) + [last]
    months = tuple(
        NextYearMonth(f"{year}-{n:02d}", Money(value, target.currency))
        for n, value in enumerate(amounts, start=1)
    )
    total = Money(sum(amounts, Decimal(0)), target.currency)
    return NextYearPreview(year, status, target, target_year, months, total)
