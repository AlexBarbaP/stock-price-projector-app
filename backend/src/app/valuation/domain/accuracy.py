"""Accuracy check: how a model's past targets fared against what the price then did.

Evaluation dates are the trading days in the analysis period with a full sell window of later
closes before the last price date and enough trailing data for the model's hard floor (spec 09,
Grill Decisions 3 and 7). Each evaluation date looks back over a trailing period like the
selected one, ending on that date. All arrays here are vectorised over evaluation dates.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
from numpy.typing import NDArray

from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.analysis_period import AnalysisPeriod
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.sell_window import SellWindow

type Indices = NDArray[np.int64]
type Values = NDArray[np.float64]

DEFAULT_MIN_SAMPLES = 20


def _read_only_indices(values: Indices) -> Indices:
    array = np.array(values, dtype=np.int64)
    if array.ndim != 1:
        raise InvalidValueError("evaluation plan indices must be one-dimensional")
    array.setflags(write=False)
    return array


@dataclass(frozen=True, slots=True, eq=False)
class EvaluationPlan:
    """Per evaluation date: its index in the series, the index of the last close on or before
    its window end, and the first index of its trailing period. Arrays are read-only."""

    indices: Indices
    window_end_index: Indices
    trailing_start_index: Indices

    def __post_init__(self) -> None:
        arrays = [
            _read_only_indices(a)
            for a in (self.indices, self.window_end_index, self.trailing_start_index)
        ]
        if len({len(a) for a in arrays}) != 1:
            raise InvalidValueError("evaluation plan arrays must have one entry per date")
        indices, window_end, trailing_start = arrays
        if bool(np.any(window_end <= indices)) or bool(np.any(trailing_start > indices)):
            raise InvalidValueError(
                "an evaluation date's window must end after it and its trailing period "
                "must start on or before it"
            )
        object.__setattr__(self, "indices", indices)
        object.__setattr__(self, "window_end_index", window_end)
        object.__setattr__(self, "trailing_start_index", trailing_start)

    def __len__(self) -> int:
        return len(self.indices)


def _as_days(dates: object) -> NDArray[np.datetime64]:
    return np.array(dates, dtype="datetime64[D]")


def _trailing_starts(
    series: PriceSeries, period: AnalysisPeriod, candidates: tuple[date, ...]
) -> NDArray[np.datetime64]:
    """The first date of each candidate's trailing period."""
    if period.custom_range is not None:
        span = timedelta(days=period.custom_range.days - 1)
        return _as_days([day - span for day in candidates])
    first = series.dates[0]
    return _as_days([period.resolve(first, day).start for day in candidates])


def evaluation_plan(
    series: PriceSeries, period: AnalysisPeriod, window: SellWindow, hard_floor: int
) -> EvaluationPlan:
    """The evaluation dates of `series` for `period` and `window` (spec 09, Grill Decision 7).

    A preset's trailing period is the preset resolved to end on the evaluation date (Max: all
    data up to it); a custom period's is its length in calendar days, ending on the date.
    """
    if hard_floor < 1:
        raise InvalidValueError(f"hard floor must be at least 1, got {hard_floor}")
    days = _as_days(series.dates)
    resolved = period.resolve(series.dates[0], series.last_date)
    lo = int(np.searchsorted(days, np.datetime64(resolved.start, "D"), side="left"))
    hi = int(np.searchsorted(days, np.datetime64(resolved.end, "D"), side="right"))
    candidates = np.arange(lo, hi, dtype=np.int64)
    candidate_dates = series.dates[lo:hi]
    window_ends = window.end_dates(days[lo:hi])
    window_end = np.searchsorted(days, window_ends, side="right").astype(np.int64) - 1
    trailing_start = np.searchsorted(
        days, _trailing_starts(series, period, candidate_dates), side="left"
    ).astype(np.int64)
    keep = (
        (window_ends <= days[-1])
        & (window_end > candidates)
        & (candidates - trailing_start + 1 >= hard_floor)
    )
    return EvaluationPlan(candidates[keep], window_end[keep], trailing_start[keep])


def _read_only_values(values: Values, name: str) -> Values:
    array = np.array(values, dtype=np.float64)
    if array.ndim != 1:
        raise InvalidValueError(f"historical {name} targets must be one-dimensional")
    array.setflags(write=False)
    return array


@dataclass(frozen=True, slots=True, eq=False)
class HistoricalTargets:
    """A model's targets on each evaluation date, NaN where it gives no value. Read-only."""

    high: Values
    fair: Values
    low: Values
    score: Values | None = None

    def __post_init__(self) -> None:
        named = {"high": self.high, "fair": self.fair, "low": self.low}
        if self.score is not None:
            named["score"] = self.score
        arrays = {name: _read_only_values(values, name) for name, values in named.items()}
        if len({len(a) for a in arrays.values()}) != 1:
            raise InvalidValueError("historical targets must have one entry per evaluation date")
        for name, array in arrays.items():
            object.__setattr__(self, name, array)

    def __len__(self) -> int:
        return len(self.high)


@dataclass(frozen=True, slots=True)
class Measured:
    """Hit rate, signed median error and median absolute error as ratios, over `samples`."""

    hit_rate: float
    median_error: float
    median_abs_error: float
    samples: int
    min_samples: int = DEFAULT_MIN_SAMPLES
    """The minimum sample count that was applied when scoring."""

    def __post_init__(self) -> None:
        if self.samples < 1:
            raise InvalidValueError(f"a measured accuracy needs samples, got {self.samples}")
        if not 0.0 <= self.hit_rate <= 1.0:
            raise InvalidValueError(f"hit rate must be within 0..1, got {self.hit_rate}")
        if not (math.isfinite(self.median_error) and math.isfinite(self.median_abs_error)):
            raise InvalidValueError("median errors must be finite")
        if self.median_abs_error < 0:
            raise InvalidValueError("median absolute error must be >= 0")


@dataclass(frozen=True, slots=True)
class NotEnoughHistory:
    """Fewer evaluation dates with targets than the minimum sample count."""

    samples: int
    min_samples: int = DEFAULT_MIN_SAMPLES
    """The minimum sample count that was applied when scoring."""

    def __post_init__(self) -> None:
        if self.samples < 0:
            raise InvalidValueError(f"sample count must be >= 0, got {self.samples}")


@dataclass(frozen=True, slots=True)
class NotApplicable:
    """The model gives no targets for this window, so there is nothing to score."""

    reason: str

    def __post_init__(self) -> None:
        if not self.reason:
            raise InvalidValueError("not applicable needs a reason")


type AccuracyResult = Measured | NotEnoughHistory | NotApplicable


def _range_max(closes: Values, first: Indices, last: Indices) -> Values:
    """max(closes[first[j] : last[j] + 1]) for every j, first <= last, without a per-date loop.

    A sparse table: level k holds the max of each run of 2**k closes; any range is covered by
    two (overlapping) runs of the largest power of two that fits.
    """
    levels = [closes]
    width = 1
    while width * 2 <= len(closes):
        previous = levels[-1]
        levels.append(np.maximum(previous[:-width], previous[width:]))
        width *= 2
    lengths = last - first + 1
    level = np.floor(np.log2(lengths)).astype(np.int64)
    result = np.empty(len(first), dtype=np.float64)
    for k in np.unique(level):
        rows = level == k
        table = levels[int(k)]
        result[rows] = np.maximum(table[first[rows]], table[last[rows] - (1 << int(k)) + 1])
    return result


def score_accuracy(
    series: PriceSeries,
    plan: EvaluationPlan,
    targets: HistoricalTargets,
    min_samples: int = DEFAULT_MIN_SAMPLES,
) -> AccuracyResult:
    """Score `targets` against what the closes did after each evaluation date.

    Hit: the highest close in (date, window end] is at or above the high target. Error:
    (close at window end - fair) / fair. Dates with a NaN high or fair target are dropped.
    """
    if min_samples < 1:
        raise InvalidValueError(f"minimum sample count must be at least 1, got {min_samples}")
    if len(targets) != len(plan):
        raise InvalidValueError("historical targets must have one entry per evaluation date")
    if len(plan) and int(plan.window_end_index.max()) >= len(series):
        raise InvalidValueError("the evaluation plan does not fit the series: made for another")
    usable = ~(np.isnan(targets.high) | np.isnan(targets.fair))
    if bool(np.any(targets.fair[usable] <= 0)):
        raise InvalidValueError("fair targets must be above 0 (or NaN for no target)")
    samples = int(np.count_nonzero(usable))
    if samples < min_samples:
        return NotEnoughHistory(samples, min_samples)
    closes = series.closes
    window_end = plan.window_end_index[usable]
    window_high = _range_max(closes, plan.indices[usable] + 1, window_end)
    fair = targets.fair[usable]
    errors = (closes[window_end] - fair) / fair
    return Measured(
        hit_rate=float(np.mean(window_high >= targets.high[usable])),
        median_error=float(np.median(errors)),
        median_abs_error=float(np.median(np.abs(errors))),
        samples=samples,
        min_samples=min_samples,
    )
