"""Pure functions around the Longevity projection (spec 11, Grill Decisions 4-8).

No I/O, no clock, no randomness, no other module: the use case passes the current shares per
held Symbol and their adjusted closes, gets the combined daily value series and the seed for
`ValuationApi.simulate_gbm`, and turns the per-path months paid into the median and Pessimistic
case Projected lifetime.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal

from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId

_SEED_BYTES = 8
MONTHS_PER_YEAR = 12
MEDIAN_PERCENTILE = 50
PESSIMISTIC_PERCENTILE = 10
_YEARS_QUANTUM = Decimal("0.1")


@dataclass(frozen=True, slots=True)
class DailyValue:
    """The holdings' combined value on one trading day (unrounded)."""

    day: date
    value: Decimal


def combined_value_series(
    holdings: Mapping[SymbolId, Decimal],
    closes_by_symbol: Mapping[SymbolId, Mapping[date, Decimal]],
) -> tuple[DailyValue, ...]:
    """Σ (current shares x adjusted close) over the held Symbols' common history, oldest first.

    The history starts at the latest first close among the held Symbols (shares > 0) and keeps
    only the days on which every held Symbol has a close. Empty when nothing is held or a held
    Symbol has no closes.
    """
    held = {symbol: shares for symbol, shares in holdings.items() if shares > 0}
    if not held:
        return ()
    days: set[date] | None = None
    for symbol in held:
        symbol_days = set(closes_by_symbol.get(symbol, {}))
        days = symbol_days if days is None else days & symbol_days
    return tuple(
        DailyValue(
            day, sum((s * closes_by_symbol[sym][day] for sym, s in held.items()), Decimal(0))
        )
        for day in sorted(days or ())
    )


def _plain(number: Decimal) -> str:
    """`10`, `10.0` and `10.000` all read `10`, so equal numbers give the same text."""
    return format(number.normalize(), "f")


def holdings_fingerprint(holdings: Mapping[SymbolId, Decimal]) -> str:
    """The held Symbols (shares > 0) and their shares, ordered by Symbol: `symbol:shares,...`."""
    held = sorted((str(symbol), shares) for symbol, shares in holdings.items() if shares > 0)
    return ",".join(f"{symbol}:{_plain(shares)}" for symbol, shares in held)


def longevity_seed(
    fingerprint: str,
    target: Money,
    paths: int,
    horizon_months: int,
    last_price_date: date,
) -> int:
    """The `ValuationApi.simulate_gbm` seed: SHA-256 of `fingerprint|target amount and
    currency|paths|horizon|last price date`, first 8 bytes big-endian unsigned. The same inputs
    give the same Longevity projection (the target amount is normalised: 10, 10.0 and 10.000
    seed alike). `last_price_date` is the last day of the combined value series."""
    text = "|".join(
        (
            fingerprint,
            f"{_plain(target.amount)} {target.currency}",
            str(paths),
            str(horizon_months),
            last_price_date.isoformat(),
        )
    )
    digest = hashlib.sha256(text.encode()).digest()
    return int.from_bytes(digest[:_SEED_BYTES], "big")


@dataclass(frozen=True, slots=True)
class ProjectedLifetime:
    """How long the holdings last: the full monthly withdrawals paid, capped at the horizon.

    `beyond_horizon` means the withdrawals were still paid at the horizon ("50+ years"); then
    `months` is the horizon.
    """

    months: int
    beyond_horizon: bool

    def __post_init__(self) -> None:
        if self.months < 0:
            raise InvalidValueError("a Projected lifetime is >= 0 months")

    @property
    def years(self) -> Decimal:
        """Months ÷ 12 to 1 decimal, half-even (ADR 0004: rounded once, when shown)."""
        return (Decimal(self.months) / MONTHS_PER_YEAR).quantize(
            _YEARS_QUANTUM, rounding=ROUND_HALF_EVEN
        )


@dataclass(frozen=True, slots=True)
class YearlyValues:
    """Value percentiles: the 10th, 50th and 90th percentile over the paths of the projected
    value after `years` full years of withdrawals (0: the start value), unrounded."""

    years: int
    p10: Decimal
    p50: Decimal
    p90: Decimal

    def __post_init__(self) -> None:
        if self.years < 0:
            raise InvalidValueError("value percentiles are for >= 0 years from now")
        if not self.p10 <= self.p50 <= self.p90:
            raise InvalidValueError("value percentiles rise with the percentile")


def end_year(today: date, months: int) -> int:
    """End year: the calendar year of the month `months` after today's month (the month a
    lifetime of `months` full withdrawals, starting this month, runs out in)."""
    if months < 0:
        raise InvalidValueError("a Projected lifetime is >= 0 months")
    return today.year + (today.month - 1 + months) // MONTHS_PER_YEAR


def _nearest_rank(ascending: Sequence[int], percentile: int) -> int:
    """Element ⌈p x N⌉ - 1 (0-based) of the sorted values, in exact integer arithmetic."""
    rank = -(-percentile * len(ascending) // 100)
    return ascending[max(rank - 1, 0)]


@dataclass(frozen=True, slots=True)
class LongevityResult:
    """The median and Pessimistic case (10th percentile) Projected lifetime over the paths."""

    median: ProjectedLifetime
    pessimistic: ProjectedLifetime
    horizon_months: int

    def __post_init__(self) -> None:
        if self.horizon_months < 1:
            raise InvalidValueError("the horizon is >= 1 month")
        for lifetime in (self.median, self.pessimistic):
            if lifetime.months > self.horizon_months:
                raise InvalidValueError("a Projected lifetime never exceeds the horizon")
            if lifetime.beyond_horizon != (lifetime.months == self.horizon_months):
                raise InvalidValueError("beyond the horizon holds exactly at the horizon")
        if self.pessimistic.months > self.median.months:
            raise InvalidValueError("the Pessimistic case never outlasts the median")

    @classmethod
    def from_months_paid(cls, months_paid: Sequence[int], horizon_months: int) -> LongevityResult:
        """Nearest-rank percentiles of the per-path months paid; a path paying the whole
        horizon (or more) lasts beyond it."""
        if horizon_months < 1:
            raise InvalidValueError("the horizon is >= 1 month")
        if not months_paid:
            raise InvalidValueError("a Longevity projection needs at least one path")
        if min(months_paid) < 0:
            raise InvalidValueError("months paid are >= 0")
        ascending = sorted(min(months, horizon_months) for months in months_paid)

        def lifetime(percentile: int) -> ProjectedLifetime:
            months = _nearest_rank(ascending, percentile)
            return ProjectedLifetime(months, beyond_horizon=months == horizon_months)

        return cls(
            median=lifetime(MEDIAN_PERCENTILE),
            pessimistic=lifetime(PESSIMISTIC_PERCENTILE),
            horizon_months=horizon_months,
        )

    @classmethod
    def no_holdings(cls, horizon_months: int) -> LongevityResult:
        """Nothing held: nothing can be withdrawn, so both cases last 0 years."""
        nothing = ProjectedLifetime(0, beyond_horizon=False)
        return cls(median=nothing, pessimistic=nothing, horizon_months=horizon_months)
