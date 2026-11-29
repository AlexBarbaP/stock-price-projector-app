"""Result types of the Longevity projection, shared by the use case, its cache port and the
Lifetime snapshot command."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_money
from app.withdrawal.application.history_stamp import HistoryStamp
from app.withdrawal.domain.longevity import (
    PESSIMISTIC_PERCENTILE,
    LongevityResult,
    ProjectedLifetime,
    YearlyValues,
    end_year,
)

LONGEVITY_PATHS = 10_000
"""Paths per Longevity projection (spec 11, Grill Decision 4)."""
LONGEVITY_HORIZON_MONTHS = 600
"""The 50-year horizon (spec 11, Grill Decision 4)."""


class LongevityStatus(StrEnum):
    OK = "ok"
    NO_TARGET = "no-target"
    """No target was passed and the current year has no Yearly target."""
    NO_HISTORY = "no-history"
    """Something is held, but the held Symbols share fewer than 3 days of closes."""


@dataclass(frozen=True, slots=True)
class LongevityKey:
    """What a Longevity projection depends on: the cache key (spec 11, Grill Decision 15)."""

    holdings_fingerprint: str
    target: Money
    paths: int
    horizon_months: int
    history_stamp: HistoryStamp
    """A new close or a backfill changes it, so a cached projection never outlives the history
    it was run on."""


@dataclass(frozen=True, slots=True)
class LongevityProjection:
    """`result` is set only with status `ok`; the history fields and the Value percentiles only
    when a simulation ran (never with no holdings). Rates are annual, 6 dp. `today` (the owner's
    date the projection was answered on) dates the End years and the percentiles; it is not part
    of the cache key, so a cached projection is answered with the day's own."""

    status: LongevityStatus
    target: Money | None
    what_if: bool
    result: LongevityResult | None = None
    paths: int = LONGEVITY_PATHS
    horizon_months: int = LONGEVITY_HORIZON_MONTHS
    pessimistic_percentile: int = PESSIMISTIC_PERCENTILE
    history_start: date | None = None
    last_price_date: date | None = None
    drift_annual: Decimal | None = None
    volatility_annual: Decimal | None = None
    yearly_values: tuple[YearlyValues, ...] = ()
    holdings_value: Money | None = None
    """Longevity assumptions: the value the paths start from (0 with no holdings)."""
    monthly_withdrawal: Money | None = None
    """Longevity assumptions: target / 12 to the cent."""
    today: date | None = None

    def until_year(self, lifetime: ProjectedLifetime) -> int | None:
        """The End year of a lifetime of this projection; None without `today`."""
        return None if self.today is None else end_year(self.today, lifetime.months)

    def calendar_year(self, values: YearlyValues) -> int | None:
        """The calendar year of a point of the Value percentiles; None without `today`."""
        return None if self.today is None else self.today.year + values.years

    def median_zero_year(self) -> int | None:
        """The first calendar year of the Value percentiles whose median value shows as zero
        (money rounding); None when it never does."""
        for values in self.yearly_values:
            year = self.calendar_year(values)
            if year is not None and round_money(values.p50) == 0:
                return year
        return None
