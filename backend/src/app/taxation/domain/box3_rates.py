"""Box 3 rates: the figures the owner enters for one year (aggregate, one per year)."""

from dataclasses import dataclass
from decimal import Decimal

from app.shared_kernel import Currency, InvalidValueError, Money

EUR = Currency("EUR")
FIRST_YEAR = 2000
DEFAULT_PARTNER_ALLOCATION = Decimal("0.5")
FRACTION_DP = 6
ALLOWANCE_DP = 2
"""Decimal places the database keeps; the domain refuses more, so nothing is rounded silently."""


class InvalidBox3RatesError(InvalidValueError):
    """A Box 3 rates value breaks an invariant; `field` names it."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field


def require_year(year: int, latest_year: int) -> None:
    """A Box 3 year runs from 2000 to `latest_year` (next year by the Clock)."""
    if year < FIRST_YEAR:
        raise InvalidBox3RatesError("year", f"year must be {FIRST_YEAR} or later.")
    if year > latest_year:
        raise InvalidBox3RatesError("year", f"year can be at most {latest_year}.")


def _capped(field: str, value: Decimal, places: int) -> None:
    exponent = value.as_tuple().exponent
    if isinstance(exponent, int) and -exponent > places:
        raise InvalidBox3RatesError(field, f"{field} can have at most {places} decimal places.")


def _fraction(field: str, value: Decimal) -> None:
    _capped(field, value, FRACTION_DP)
    if not Decimal(0) <= value <= Decimal(1):
        raise InvalidBox3RatesError(field, f"{field} must be between 0 and 1.")


@dataclass(frozen=True, slots=True)
class Box3Rates:
    """Deemed return, Tax-free allowance per person, rate, Fiscal partner and Owner's allocation
    for a year. Fractions are `Decimal` in [0, 1]. Build with `define`, which applies the
    defaults and the upper year limit."""

    year: int
    deemed_return: Decimal
    allowance_per_person: Money
    rate: Decimal
    fiscal_partner: bool
    owners_allocation: Decimal

    def __post_init__(self) -> None:
        require_year(self.year, self.year)  # the upper limit is the Clock's, checked by `define`
        _fraction("deemed_return", self.deemed_return)
        _fraction("rate", self.rate)
        _fraction("owners_allocation", self.owners_allocation)
        if self.allowance_per_person.currency != EUR:
            raise InvalidBox3RatesError("allowance_per_person", "The allowance is in EUR.")
        if self.allowance_per_person.amount < 0:
            raise InvalidBox3RatesError("allowance_per_person", "The allowance can't be negative.")
        _capped("allowance_per_person", self.allowance_per_person.amount, ALLOWANCE_DP)
        if not self.fiscal_partner and self.owners_allocation != 1:
            raise InvalidBox3RatesError(
                "owners_allocation", "Without a fiscal partner the allocation must be 1."
            )

    @classmethod
    def define(
        cls,
        *,
        year: int,
        deemed_return: Decimal,
        allowance_per_person: Money,
        rate: Decimal,
        fiscal_partner: bool,
        owners_allocation: Decimal | None,
        latest_year: int,
    ) -> Box3Rates:
        """The rates of `year` (at most `latest_year`, next year by the Clock). A missing
        allocation is 1 without a partner and 0.5 with one."""
        require_year(year, latest_year)
        if owners_allocation is None:
            owners_allocation = DEFAULT_PARTNER_ALLOCATION if fiscal_partner else Decimal(1)
        return cls(
            year, deemed_return, allowance_per_person, rate, fiscal_partner, owners_allocation
        )
