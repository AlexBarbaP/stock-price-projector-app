"""The Withdrawal settings aggregate: the valuation scaling multipliers (one per installation)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.shared_kernel.errors import InvalidValueError

MAX_MULTIPLIER = Decimal(3)
MULTIPLIER_DP = 2


def _check(name: str, value: Decimal) -> None:
    if not value.is_finite() or not Decimal(0) <= value <= MAX_MULTIPLIER:
        raise InvalidValueError(f"the {name} multiplier must be 0..{MAX_MULTIPLIER}")
    if value != value.quantize(Decimal(1).scaleb(-MULTIPLIER_DP)):
        raise InvalidValueError(f"the {name} multiplier has at most {MULTIPLIER_DP} decimals")


@dataclass(frozen=True, slots=True)
class WithdrawalSettings:
    """Multiplier of the month's base amount by portfolio label (overpriced, on price,
    underpriced). Defaults x1.5, x0.75, x0."""

    overpriced: Decimal = Decimal("1.5")
    on_price: Decimal = Decimal("0.75")
    underpriced: Decimal = Decimal(0)

    def __post_init__(self) -> None:
        _check("overpriced", self.overpriced)
        _check("on price", self.on_price)
        _check("underpriced", self.underpriced)

    def rescale(
        self, overpriced: Decimal, on_price: Decimal, underpriced: Decimal
    ) -> WithdrawalSettings:
        """The settings with all three multipliers replaced."""
        return WithdrawalSettings(overpriced, on_price, underpriced)
