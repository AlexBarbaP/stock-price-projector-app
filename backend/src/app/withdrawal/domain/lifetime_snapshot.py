"""The Lifetime snapshot aggregate: a year's Projected lifetime at its saved Yearly target, kept
for year-over-year tracking (spec 11, Grill Decision 15). One per year; the latest wins."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.money import Money
from app.withdrawal.domain.longevity import LongevityResult, ProjectedLifetime
from app.withdrawal.domain.withdrawal_year import MAX_YEAR, MIN_YEAR, YEAR_CURRENCY


@dataclass(frozen=True, slots=True)
class LifetimeSnapshot:
    year: int
    target: Money
    result: LongevityResult
    computed_at: datetime

    def __post_init__(self) -> None:
        if not MIN_YEAR <= self.year <= MAX_YEAR:
            raise InvalidValueError(f"year must be {MIN_YEAR}..{MAX_YEAR}")
        if self.target.currency != YEAR_CURRENCY or self.target.amount < 0:
            raise InvalidValueError("the target is a EUR amount >= 0")
        if self.computed_at.utcoffset() is None:
            raise InvalidValueError("computed_at is timezone-aware")
        horizon = self.result.horizon_months
        if max(self.result.median.months, self.result.pessimistic.months) > horizon:
            raise InvalidValueError("a Projected lifetime never exceeds the horizon")

    @classmethod
    def restore(
        cls,
        year: int,
        target: Money,
        median_months: int,
        pessimistic_months: int,
        horizon_months: int,
        computed_at: datetime,
    ) -> LifetimeSnapshot:
        """From stored months: a lifetime at the horizon lasts beyond it (as when projected)."""

        def lifetime(months: int) -> ProjectedLifetime:
            return ProjectedLifetime(months, beyond_horizon=months == horizon_months)

        result = LongevityResult(
            lifetime(median_months), lifetime(pessimistic_months), horizon_months
        )
        return cls(year, target, result, computed_at)
