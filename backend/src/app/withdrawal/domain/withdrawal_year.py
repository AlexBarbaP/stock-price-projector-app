"""The Withdrawal year aggregate: the yearly target and the dividends flag of one calendar year."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.shared_kernel.currency import Currency
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.money import Money

MIN_YEAR = 2000
MAX_YEAR = 2100
YEAR_CURRENCY = Currency("EUR")
_CENT = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class WithdrawalYear:
    """Keyed by the calendar year. The target is in euros and never negative."""

    year: int
    target: Money
    dividends_count: bool = True

    def __post_init__(self) -> None:
        if not MIN_YEAR <= self.year <= MAX_YEAR:
            raise InvalidValueError(f"year must be {MIN_YEAR}..{MAX_YEAR}")
        if self.target.currency != YEAR_CURRENCY:
            raise InvalidValueError("the yearly target is in EUR")
        if self.target.amount < Decimal(0):
            raise InvalidValueError("the yearly target must be >= 0")
        if self.target.amount != self.target.amount.quantize(_CENT):
            raise InvalidValueError("the yearly target has at most 2 decimals")

    def revise(self, target: Money, dividends_count: bool) -> WithdrawalYear:
        """The same year with a new target and dividends flag."""
        return WithdrawalYear(self.year, target, dividends_count)
