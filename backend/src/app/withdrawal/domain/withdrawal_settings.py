"""The Withdrawal settings aggregate: the valuation scaling multipliers (one per installation)."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.withdrawal.domain.portfolio_label import ValuationScaling


@dataclass(frozen=True, slots=True)
class WithdrawalSettings:
    """The Valuation scaling: the multiplier of the month's base amount by Portfolio label.
    Defaults x1.5, x0.75, x0; `ValuationScaling` checks each multiplier."""

    scaling: ValuationScaling = field(default_factory=ValuationScaling)

    def rescale(self, scaling: ValuationScaling) -> WithdrawalSettings:
        """The settings with all three multipliers replaced."""
        return WithdrawalSettings(scaling)
