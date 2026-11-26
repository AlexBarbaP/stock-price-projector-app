"""Monte Carlo historical targets: the GBM model on every evaluation date at once.

Accuracy reads only the end-of-window percentiles, so each path on a date is one exact GBM draw
of the log price at the window end, N(mu * n, sigma^2 * n) with n that date's weekday steps,
instead of n daily steps (spec 09, Grill Decision 2). Drift and volatility come from the date's
trailing log returns through cumulative sums. One injected generator draws every date's paths
in date order; low / fair / high are the 10th / 50th / 90th percentiles of the terminal price,
interpolated exactly as `numpy.percentile` interpolates the live model's terminal prices.
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray

from app.valuation.domain.accuracy import EvaluationPlan, HistoricalTargets, Indices, Values
from app.valuation.domain.gbm import VOLATILITY_TOLERANCE
from app.valuation.domain.historical_targets.common import window_end_days
from app.valuation.domain.models.monte_carlo import HARD_FLOOR, PERCENTILES, MonteCarloParams
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.sell_window import SellWindow

# Paths per evaluation date in the backtest; live targets keep the settings' count (10,000).
BACKTEST_PATHS = 1_000
# Evaluation dates drawn at once: bounds memory to _DATE_BLOCK x BACKTEST_PATHS floats. Draws run
# in C order, so the stream (and every result) is the same whatever the block size.
_DATE_BLOCK = 256


def _interpolation(paths: int) -> tuple[Indices, Indices, Values]:
    """Per percentile: the lower and upper order statistic and the weight of the upper one."""
    positions = np.array(PERCENTILES, dtype=np.float64) / 100.0 * (paths - 1)
    lower = np.floor(positions).astype(np.int64)
    upper = np.minimum(lower + 1, paths - 1)
    return lower, upper, positions - lower


def trailing_gbm(series: PriceSeries, plan: EvaluationPlan) -> tuple[Values, Values]:
    """Per evaluation date: drift and volatility of its trailing slice, as `estimate_gbm`.

    Returns are taken relative to the first one before summing, which keeps the variance free
    of cancellation for a near-exponential series and uses no close after any date.
    """
    returns = np.diff(np.log(series.closes))
    shift = float(returns[0]) if len(returns) else 0.0
    centred = returns - shift
    sums = np.concatenate(([0.0], np.cumsum(centred)))
    squares = np.concatenate(([0.0], np.cumsum(centred * centred)))
    start, end = plan.trailing_start_index, plan.indices
    count = np.maximum(end - start, 1)
    mean = (sums[end] - sums[start]) / count
    variance = np.maximum((squares[end] - squares[start]) / count - mean * mean, 0.0)
    volatility = np.sqrt(variance)
    return mean + shift, np.where(volatility < VOLATILITY_TOLERANCE, 0.0, volatility)


def _steps(series: PriceSeries, plan: EvaluationPlan, window: SellWindow) -> Values:
    """Per evaluation date: weekdays after it up to and including its window's end date."""
    one_day = np.timedelta64(1, "D")
    dates = np.array(series.dates, dtype="datetime64[D]")
    ends = dates[0] + window_end_days(series, plan, window)
    return np.busday_count(dates[plan.indices] + one_day, ends + one_day).astype(np.float64)


def _terminal_order_statistics(
    rng: np.random.Generator, dates: int, lower: Indices, upper: Indices
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Per date and percentile: the lower and upper order statistic of its standard normals."""
    kth = np.unique(np.concatenate((lower, upper)))
    low_z = np.empty((dates, len(lower)), dtype=np.float64)
    high_z = np.empty((dates, len(lower)), dtype=np.float64)
    for first in range(0, dates, _DATE_BLOCK):
        block = min(_DATE_BLOCK, dates - first)
        draws = np.partition(rng.standard_normal((block, BACKTEST_PATHS)), kth, axis=1)
        low_z[first : first + block] = draws[:, lower]
        high_z[first : first + block] = draws[:, upper]
    return low_z, high_z


def historical_targets_monte_carlo(
    series: PriceSeries,
    plan: EvaluationPlan,
    window: SellWindow,
    params: MonteCarloParams,
    rng: np.random.Generator,
) -> HistoricalTargets:
    """Percentile targets on every evaluation date from `BACKTEST_PATHS` exact terminal draws.

    `params` is not read: the backtest always draws `BACKTEST_PATHS` paths per date. The model
    gives no score. A date below the hard floor or with targets out of range is NaN.
    """
    del params
    dates = len(plan)
    drift, volatility = trailing_gbm(series, plan)
    steps = _steps(series, plan, window)
    lower, upper, weight = _interpolation(BACKTEST_PATHS)
    low_z, high_z = _terminal_order_statistics(rng, dates, lower, upper)
    centre = (np.log(series.closes[plan.indices]) + drift * steps)[:, None]
    spread = (volatility * np.sqrt(steps))[:, None]
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        below = np.exp(centre + spread * low_z)
        above = np.exp(centre + spread * high_z)
        targets = below + weight * (above - below)
    usable = (plan.indices - plan.trailing_start_index + 1 >= HARD_FLOOR) & np.all(
        np.isfinite(targets) & (targets > 0), axis=1
    )
    targets[~usable] = math.nan
    return HistoricalTargets(high=targets[:, 2], fair=targets[:, 1], low=targets[:, 0])
