"""Historical targets of the log-linear trend channel: a rolling least-squares fit per date.

Each evaluation date fits log(close) against calendar days over its trailing slice, from
cumulative sums of t, t², y, t·y and y². Dates are taken in blocks; each block first subtracts
a reference line (the exact fit on its first date's trailing slice, so no close after any date
of the block enters it) and sums what is left, which keeps cancellation in the sums small (a
fit is unchanged by subtracting a line). Sums of t and t² are integers and exact. Where the
residual spread is too small to tell apart from the sums' rounding, a date whose spread is
surely below the live model's tolerance has no width; only a date that is neither runs the
live model on its slice.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from app.valuation.domain.accuracy import EvaluationPlan, HistoricalTargets, Indices
from app.valuation.domain.historical_targets.common import (
    Days,
    Values,
    series_days,
    window_end_days,
)
from app.valuation.domain.horizon import Horizon
from app.valuation.domain.models import trend_channel
from app.valuation.domain.models.common import LOG_LIMIT
from app.valuation.domain.models.trend_channel import (
    HARD_FLOOR,
    SCORE_PER_SIGMA,
    SIGMA_TOLERANCE,
    TrendChannelParams,
)
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.sell_window import SellWindow
from app.valuation.domain.valuation import SCORE_LIMIT

# Evaluation dates sharing one reference line.
_BLOCK = 128
# A spread is trusted when its square clears the sums' rounding bound by this factor.
_TRUST = 1e6
_EPS = float(np.finfo(np.float64).eps)


def _live_on_slice(
    series: PriceSeries,
    plan: EvaluationPlan,
    at: int,
    window: SellWindow,
    params: TrendChannelParams,
    rng: np.random.Generator,
) -> tuple[float, float, float, float]:
    index = int(plan.indices[at])
    start = int(plan.trailing_start_index[at])
    trailing = PriceSeries(series.dates[start : index + 1], series.closes[start : index + 1])
    horizon = Horizon.of(window, series.dates[index], float(series.closes[index]))
    result = trend_channel.run(trailing, horizon, params, HARD_FLOOR, rng)
    nan = float("nan")
    score = nan if result.score is None else result.score
    if result.targets is None:
        return nan, nan, nan, score
    return result.targets.low, result.targets.fair, result.targets.high, score


@dataclass(frozen=True, slots=True)
class _RollingFit:
    """Per evaluation date: the least-squares line through its trailing (t, y) points, as
    y = mean_y + slope (t - mean_t), the population spread of the residuals, and whether that
    spread could not be told apart from rounding (the date then runs the live model)."""

    mean_t: Values
    mean_y: Values
    slope: Values
    sigma: Values
    undecided: NDArray[np.bool_]


def _reference(t: Values, logs: Values, start: int, index: int) -> tuple[float, float, float]:
    """The exact least-squares line through closes[start : index + 1]: mean t, mean y, slope."""
    days, ys = t[start : index + 1], logs[start : index + 1]
    mean_t, mean_y = float(days.mean()), float(ys.mean())
    centred = days - mean_t
    sxx = float(np.dot(centred, centred))
    slope = float(np.dot(centred, ys - mean_y)) / sxx if sxx > 0 else 0.0
    return mean_t, mean_y, slope


def _block_fit(
    days: Days, logs: Values, starts: Indices, ends: Indices
) -> tuple[Values, Values, Values, Values, Values]:
    """Mean t, mean y, slope, residual variance and its rounding bound for one block of dates."""
    t = days.astype(np.float64)
    lo, hi = int(starts.min()), int(ends.max())
    ref_t, ref_y, ref_slope = _reference(t, logs, int(starts[0]), int(ends[0]))
    local = days[lo : hi + 1] - days[lo]
    rest = logs[lo : hi + 1] - (ref_y + ref_slope * (t[lo : hi + 1] - ref_t))
    first, past = starts - lo, ends - lo + 1
    n = past - first

    def window_sum[T: (np.int64, np.float64)](values: NDArray[T]) -> NDArray[T]:
        cumulative = np.concatenate((np.zeros(1, dtype=values.dtype), np.cumsum(values)))
        return np.asarray(cumulative[past] - cumulative[first], dtype=values.dtype)

    sum_t = window_sum(local)
    sxx = (n * window_sum(local * local) - sum_t * sum_t) / n
    mean_t = sum_t / n
    sum_y = window_sum(rest)
    mean_rest = sum_y / n
    sxy = window_sum(local.astype(np.float64) * rest) - mean_t * sum_y
    squares = np.concatenate(([0.0], np.cumsum(rest * rest)))
    syy = squares[past] - squares[first] - mean_rest * sum_y
    slope = sxy / sxx
    variance = np.maximum(syy - slope * sxy, 0.0) / n
    rounding = _EPS * past * squares[past] / n
    absolute_t = days[lo] + mean_t
    mean_y = ref_y + ref_slope * (absolute_t - ref_t) + mean_rest
    return absolute_t, mean_y, ref_slope + slope, variance, rounding


def _rolling_fit(days: Days, logs: Values, plan: EvaluationPlan) -> _RollingFit:
    parts = [
        _block_fit(
            days,
            logs,
            plan.trailing_start_index[first : first + _BLOCK],
            plan.indices[first : first + _BLOCK],
        )
        for first in range(0, len(plan), _BLOCK)
    ]
    empty = np.empty(0, dtype=np.float64)
    mean_t, mean_y, slope, variance, rounding = (
        np.concatenate([p[k] for p in parts]) if parts else empty for k in range(5)
    )
    trusted = variance >= _TRUST * rounding
    exact = ~trusted & (variance + _TRUST * rounding < SIGMA_TOLERANCE**2)
    sigma = np.where(trusted, np.sqrt(variance), 0.0)
    sigma = np.where(sigma < SIGMA_TOLERANCE, 0.0, sigma)
    return _RollingFit(mean_t, mean_y, slope, sigma, ~trusted & ~exact)


def _score(residual: Values, sigma: Values) -> Values:
    """Today's close against the trend at its date in sigmas x 50, capped; no width: 0 or cap."""
    with np.errstate(divide="ignore", invalid="ignore"):
        raw = np.where(sigma > 0, residual / sigma * SCORE_PER_SIGMA, np.sign(residual) * np.inf)
    raw = np.where((sigma <= 0) & (np.abs(residual) < SIGMA_TOLERANCE), 0.0, raw)
    return np.clip(raw, -SCORE_LIMIT, SCORE_LIMIT)


def historical_targets_trend_channel(
    series: PriceSeries,
    plan: EvaluationPlan,
    window: SellWindow,
    params: TrendChannelParams,
    rng: np.random.Generator,
) -> HistoricalTargets:
    """The trend channel's low / fair / high and score on every evaluation date, as the live
    model gives them on that date's trailing slice with today's price its close."""
    days = series_days(series)
    logs = np.log(series.closes)
    t = days.astype(np.float64)
    n = plan.indices - plan.trailing_start_index + 1
    with np.errstate(divide="ignore", invalid="ignore"):
        fit = _rolling_fit(days, logs, plan)
    enough = n >= HARD_FLOOR
    sigma = np.where(enough, fit.sigma, np.nan)

    def log_trend(at_days: Values) -> Values:
        return fit.mean_y + fit.slope * (at_days - fit.mean_t)

    residual = logs[plan.indices] - log_trend(t[plan.indices])
    log_fair = log_trend(window_end_days(series, plan, window).astype(np.float64))
    half_width = params.k * sigma
    in_range = (np.abs(log_fair) + half_width) < LOG_LIMIT
    log_fair = np.where(in_range, log_fair, np.nan)
    low = np.exp(log_fair - half_width)
    fair = np.exp(log_fair)
    high = np.exp(log_fair + half_width)
    score = np.where(enough, _score(residual, sigma), np.nan)
    for at in np.flatnonzero(enough & fit.undecided):
        low[at], fair[at], high[at], score[at] = _live_on_slice(
            series, plan, int(at), window, params, rng
        )
    return HistoricalTargets(high=high, fair=fair, low=low, score=score)
