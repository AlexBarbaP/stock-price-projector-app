"""Technical historical targets: the technical model on every evaluation date at once.

Each evaluation date is "today" for its trailing slice, so its own close is the newest value.
Bollinger bands and the moving average read the last closes before each date through a sliding
view; Wilder's RSI, which starts over at each slice's first close, is rebuilt from one global
Wilder-smoothed sequence: the smoothing is linear, so the average from a slice start s on date
i is a^m (seed(s) - F[s + L]) + F[i], with a = (L - 1) / L and m the smoothing steps. Targets
exist only for short windows (spec 08); the score feeds the target-source consensus.
"""

from __future__ import annotations

import math

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from app.valuation.domain.accuracy import (
    EvaluationPlan,
    HistoricalTargets,
    Indices,
    NotApplicable,
    Values,
)
from app.valuation.domain.models.technical import (
    DISTANCE_FOR_FULL_SCORE,
    LONG_WINDOW_REASON,
    NEUTRAL_RSI,
    PERCENT_B_SCALE,
    RSI_SCALE,
    TechnicalParams,
)
from app.valuation.domain.price_series import Closes, PriceSeries
from app.valuation.domain.sell_window import SellWindow
from app.valuation.domain.valuation import SCORE_LIMIT

# As the live model: band width below this share of the middle band means collapsed bands.
_WIDTH_TOLERANCE = 1e-12
# A Wilder average below this share of the close is rounding noise from the rebuild: zero.
_AVERAGE_TOLERANCE = 1e-12


def _trailing_windows(closes: Closes, ends: Indices, length: int) -> Values:
    """Per end index: the `length` closes up to and including it (rows before the start are
    clipped to the first window; callers mask dates with fewer closes)."""
    if len(closes) < length:
        return np.full((len(ends), length), math.nan)
    rows = np.clip(ends - length + 1, 0, None)
    return sliding_window_view(closes, length)[rows]


def _bands(closes: Closes, ends: Indices, params: TechnicalParams) -> tuple[Values, Values]:
    """Per end index: the middle band and the half width of the Bollinger bands."""
    recent = _trailing_windows(closes, ends, params.bollinger_length)
    return recent.mean(axis=1), params.bollinger_width * recent.std(axis=1)


def _wilder_averages(values: Values, plan: EvaluationPlan, length: int) -> Values:
    """Per date: Wilder's average of `values` (one per change) over its trailing slice; NaN
    everywhere when the series holds fewer changes than `length` (no slice can seed it)."""
    if len(values) < length:
        return np.full(len(plan), math.nan)
    factor = (length - 1) / length
    smoothed = np.zeros(len(values) + 1)
    for k, value in enumerate(values.tolist()):
        smoothed[k + 1] = factor * smoothed[k] + (1 - factor) * value
    first = np.clip(plan.trailing_start_index, 0, max(len(values) - length, 0))
    seeds = sliding_window_view(values, length)[first].mean(axis=1)
    steps = np.maximum(plan.indices - first - length, 0)
    return factor**steps * (seeds - smoothed[first + length]) + smoothed[plan.indices]


def _rsi(closes: Closes, plan: EvaluationPlan, length: int) -> Values:
    """Per date: Wilder's RSI of its trailing slice (flat is 50, no losses is 100)."""
    changes = np.diff(closes)
    gain = _wilder_averages(np.clip(changes, 0.0, None), plan, length)
    loss = _wilder_averages(np.clip(-changes, 0.0, None), plan, length)
    # Safe: this differs from the live rsi only for an RSI within ~1e-9 of 0 or 100, where the
    # RSI sub-score is capped at +/-100 anyway, so the score is unchanged.
    noise = _AVERAGE_TOLERANCE * closes[plan.indices]
    gain = np.where(np.abs(gain) < noise, 0.0, gain)
    loss = np.where(np.abs(loss) < noise, 0.0, loss)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = 100.0 - 100.0 / (1.0 + gain / loss)
    return np.where(loss == 0, np.where(gain == 0, NEUTRAL_RSI, 100.0), ratio)


def _capped(raw: Values) -> Values:
    return np.clip(raw, -SCORE_LIMIT, SCORE_LIMIT)


def _scores(closes: Closes, plan: EvaluationPlan, params: TechnicalParams) -> Values:
    """Per date: the indicator score, NaN below the score's hard floor."""
    today = closes[plan.indices]
    average = _trailing_windows(closes, plan.indices, params.moving_average_length).mean(axis=1)
    middle, half = _bands(closes, plan.indices, params)
    width = 2 * half
    with np.errstate(divide="ignore", invalid="ignore"):
        percent_b = np.where(
            width <= _WIDTH_TOLERANCE * np.abs(middle), 0.5, (today - (middle - half)) / width
        )
    subscores = (
        (today / average - 1.0) / DISTANCE_FOR_FULL_SCORE * 100.0,
        (percent_b - 0.5) * PERCENT_B_SCALE,
        (_rsi(closes, plan, params.rsi_length) - NEUTRAL_RSI) * RSI_SCALE,
    )
    score = _capped((_capped(subscores[0]) + _capped(subscores[1]) + _capped(subscores[2])) / 3)
    have = plan.indices - plan.trailing_start_index + 1
    return np.where(have >= params.score_floor, score, math.nan)


def historical_targets_technical(
    series: PriceSeries,
    plan: EvaluationPlan,
    window: SellWindow,
    params: TechnicalParams,
    rng: np.random.Generator,
) -> HistoricalTargets | NotApplicable:
    """Bollinger targets and the score on every evaluation date; `rng` is unused.

    A window over 3 months is not applicable. A date with fewer closes than the bands need, or
    with the lower band at or below 0, has NaN targets; below the score's floor, a NaN score.
    """
    del rng
    if not window.is_short():
        return NotApplicable(LONG_WINDOW_REASON)
    closes = series.closes
    middle, half = _bands(closes, plan.indices, params)
    lower, upper = middle - half, middle + half
    have = plan.indices - plan.trailing_start_index + 1
    usable = (have >= params.bollinger_length) & (lower > 0)
    return HistoricalTargets(
        high=np.where(usable, upper, math.nan),
        fair=np.where(usable, middle, math.nan),
        low=np.where(usable, lower, math.nan),
        score=_scores(closes, plan, params),
    )
