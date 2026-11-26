"""Historical targets of the log-linear trend channel: a rolling least-squares fit per date.

Each evaluation date fits log(close) against calendar days over its trailing slice, from
cumulative sums of t, t², y, t·y and y² (t: days after the series' first close, y: log close
minus the first log close; a fit is unchanged by shifting either axis). Sums of t and t² are
integers and exact. Where the residual spread from the sums is near zero, cancellation in
the sums would dominate it, so those dates run the live model on their slice instead.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.valuation.domain.accuracy import EvaluationPlan, HistoricalTargets
from app.valuation.domain.historical_targets.common import (
    Days,
    Values,
    series_days,
    trailing_sum,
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

# Below this residual spread the sums are not trusted; real price series sit far above it.
DIRECT_FIT_BELOW = 1e-6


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
    y = mean_y + slope (t - mean_t), and the population spread of the residuals."""

    mean_t: Values
    mean_y: Values
    slope: Values
    sigma: Values


def _rolling_fit(days: Days, y: Values, plan: EvaluationPlan, n: Days) -> _RollingFit:
    t = days.astype(np.float64)
    sum_t = trailing_sum(days, plan)
    sxx = (n * trailing_sum(days * days, plan) - sum_t * sum_t) / n
    mean_t = sum_t / n
    sum_y = trailing_sum(y, plan)
    mean_y = sum_y / n
    sxy = trailing_sum(t * y, plan) - mean_t * sum_y
    syy = trailing_sum(y * y, plan) - mean_y * sum_y
    slope = sxy / sxx
    sigma = np.sqrt(np.maximum(syy - slope * sxy, 0.0) / n)
    return _RollingFit(mean_t, mean_y, slope, np.where(sigma < SIGMA_TOLERANCE, 0.0, sigma))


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
        fit = _rolling_fit(days, logs - logs[0], plan, n)
    enough = n >= HARD_FLOOR
    sigma = np.where(enough, fit.sigma, np.nan)

    def log_trend(at_days: Values) -> Values:
        return logs[0] + fit.mean_y + fit.slope * (at_days - fit.mean_t)

    residual = logs[plan.indices] - log_trend(t[plan.indices])
    log_fair = log_trend(window_end_days(series, plan, window).astype(np.float64))
    half_width = params.k * sigma
    in_range = (np.abs(log_fair) + half_width) < LOG_LIMIT
    log_fair = np.where(in_range, log_fair, np.nan)
    low = np.exp(log_fair - half_width)
    fair = np.exp(log_fair)
    high = np.exp(log_fair + half_width)
    score = np.where(enough, _score(residual, sigma), np.nan)
    for at in np.flatnonzero(enough & (sigma < DIRECT_FIT_BELOW)):
        low[at], fair[at], high[at], score[at] = _live_on_slice(
            series, plan, int(at), window, params, rng
        )
    return HistoricalTargets(high=high, fair=fair, low=low, score=score)
