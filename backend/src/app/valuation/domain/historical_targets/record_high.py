"""Historical targets of the record high / drawdown model on every evaluation date.

Per date the trailing slice gives the record high, the CAGR from its first close, and its
daily drawdowns (1 - close / running maximum since the slice start), whose median and ranks
set low and the score. When every date trails from the same start (Max, or a period clamped to
the series start) the drawdowns are one expanding sequence, kept in a sorted list that yields
the median and the ranks as it grows. Otherwise each date's slice is laid out as a row,
padded to the longest, and the rows are handled together in blocks.
"""

from __future__ import annotations

from bisect import bisect_left, insort
from dataclasses import dataclass

import numpy as np

from app.valuation.domain.accuracy import EvaluationPlan, HistoricalTargets
from app.valuation.domain.historical_targets.common import (
    Days,
    Values,
    horizon_years,
    series_days,
    window_end_days,
)
from app.valuation.domain.models.common import LOG_LIMIT
from app.valuation.domain.models.record_high import HARD_FLOOR, RecordHighParams
from app.valuation.domain.price_series import Closes, PriceSeries
from app.valuation.domain.sell_window import DAYS_PER_YEAR, SellWindow
from app.valuation.domain.valuation import SCORE_LIMIT

# Padded cells per block of rows: bounds the memory of the row layout (about 16 MB of floats).
BLOCK_CELLS = 2_000_000


@dataclass(frozen=True, slots=True)
class _Drawdowns:
    """Per evaluation date: the slice's record high, median drawdown, today's (the date's)
    drawdown, and the days with a drawdown below today's and below the deepest."""

    peak: Values
    median: Values
    today: Values
    below_today: Values
    below_deepest: Values


def _expanding(closes: Closes, plan: EvaluationPlan) -> _Drawdowns:
    """All dates trail from one start: one pass, drawdowns kept sorted as they arrive."""
    start = int(plan.trailing_start_index[0])
    count = len(plan)
    stats = np.empty((5, count), dtype=np.float64)
    ordered: list[float] = []
    peak = float(closes[start])
    at = 0
    for index in range(start, int(plan.indices[-1]) + 1):
        close = float(closes[index])
        peak = max(peak, close)
        drawdown = 1.0 - close / peak
        insort(ordered, drawdown)
        if index != plan.indices[at]:
            continue
        size = len(ordered)
        median = (ordered[(size - 1) // 2] + ordered[size // 2]) / 2.0
        below_today = bisect_left(ordered, drawdown)
        below_deepest = bisect_left(ordered, ordered[-1])
        stats[:, at] = (peak, median, drawdown, below_today, below_deepest)
        at += 1
    return _Drawdowns(*stats)


def _rows(closes: Closes, first: Days, last: Days) -> Values:
    """Drawdown statistics of slices closes[first[r] : last[r] + 1], one row per slice."""
    lengths = last - first + 1
    columns = np.arange(int(lengths.max()))
    inside = columns < lengths[:, None]
    positions = np.minimum(first[:, None] + columns, last[:, None])
    running_max = np.maximum.accumulate(closes[positions], axis=1)
    drawdowns = np.where(inside, 1.0 - closes[positions] / running_max, np.inf)
    ordered = np.sort(drawdowns, axis=1)
    rows = np.arange(len(first))
    median = (ordered[rows, (lengths - 1) // 2] + ordered[rows, lengths // 2]) / 2.0
    today = drawdowns[rows, lengths - 1]
    deepest = ordered[rows, lengths - 1]
    below_today = np.count_nonzero(drawdowns < today[:, None], axis=1)
    below_deepest = np.count_nonzero(drawdowns < deepest[:, None], axis=1)
    peak = running_max[rows, lengths - 1]
    return np.stack((peak, median, today, below_today, below_deepest)).astype(np.float64)


def _per_slice(closes: Closes, plan: EvaluationPlan) -> _Drawdowns:
    """Dates trail from different starts: padded rows, in blocks of bounded size."""
    longest = int((plan.indices - plan.trailing_start_index).max()) + 1
    block = max(1, BLOCK_CELLS // longest)
    stats = np.empty((5, len(plan)), dtype=np.float64)
    for begin in range(0, len(plan), block):
        end = begin + block
        stats[:, begin:end] = _rows(
            closes, plan.trailing_start_index[begin:end], plan.indices[begin:end]
        )
    return _Drawdowns(*stats)


def _drawdowns(closes: Closes, plan: EvaluationPlan) -> _Drawdowns:
    starts = plan.trailing_start_index
    if bool(np.all(starts == starts[0])):
        return _expanding(closes, plan)
    return _per_slice(closes, plan)


def _score(drawdowns: _Drawdowns) -> Values:
    """100 - 200 x F, F = days below today's drawdown / days below the deepest, capped at 1;
    +100 at a record or when the slice never fell."""
    with np.errstate(divide="ignore", invalid="ignore"):
        fraction = np.minimum(drawdowns.below_today / drawdowns.below_deepest, 1.0)
    raw = np.where(drawdowns.today > 0, 100.0 - 200.0 * fraction, 100.0)
    return np.clip(raw, -SCORE_LIMIT, SCORE_LIMIT)


def historical_targets_record_high(
    series: PriceSeries,
    plan: EvaluationPlan,
    window: SellWindow,
    params: RecordHighParams,
    rng: np.random.Generator,
) -> HistoricalTargets:
    """The record high model's low / fair / high and score on every evaluation date, as the
    live model gives them on that date's trailing slice with today's price its close."""
    del params, rng
    if len(plan) == 0:
        empty = np.empty(0, dtype=np.float64)
        return HistoricalTargets(high=empty, fair=empty, low=empty, score=empty)
    closes = series.closes
    days = series_days(series)
    index, start = plan.indices, plan.trailing_start_index
    drawdowns = _drawdowns(closes, plan)
    logs = np.log(closes)
    enough = index - start + 1 >= HARD_FLOOR
    years = np.where(enough, days[index] - days[start], 1) / DAYS_PER_YEAR
    log_growth = np.where(enough, (logs[index] - logs[start]) / years, np.nan)
    log_growth = log_growth * horizon_years(days, plan, window_end_days(series, plan, window))
    log_low = logs[index] + log_growth + np.log1p(-drawdowns.median)
    log_high = np.log(drawdowns.peak) + log_growth
    in_range = enough & (np.abs(log_low) < LOG_LIMIT) & (np.abs(log_high) < LOG_LIMIT)
    growth = np.where(in_range, np.exp(np.where(in_range, log_growth, 0.0)), np.nan)
    fair = closes[index] * growth
    return HistoricalTargets(
        high=drawdowns.peak * growth,
        fair=fair,
        low=fair * (1.0 - drawdowns.median),
        score=np.where(enough, _score(drawdowns), np.nan),
    )
