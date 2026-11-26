"""Historical targets of the record high / drawdown model on every evaluation date.

Per date the trailing slice gives the record high, the CAGR from its first close, and its
daily drawdowns (1 - close / running maximum since the slice start), whose median and ranks
set low and the score. When every date trails from the same start (Max, or a period clamped to
the series start) the drawdowns are one expanding sequence, kept in a sorted list that yields
the median and the ranks as it grows. Otherwise the dates go in blocks of neighbours whose
slices overlap: once the running maximum from the block's latest start reaches every row's
earlier maximum, all rows share their drawdowns up to the block's earliest date, so that core
is sorted once and each row merges in only its own few drawdowns at either end. The results
are the same floats the live model computes on each slice.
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


@dataclass(frozen=True, slots=True)
class _Merged:
    """A block's drawdowns: the core every row shares (sorted) and each row's own fringe
    (sorted, +inf padded), with the fringe cells' positions in the merged order."""

    core: Values
    fringe: Values
    size: Days
    position: Days

    @classmethod
    def of(cls, core: Values, fringe: Values) -> _Merged:
        # One +inf column at least, so a row with no fringe still indexes it.
        padding = np.full((len(fringe), 1), np.inf)
        fringe = np.sort(np.concatenate((fringe, padding), axis=1), axis=1)
        valid = np.isfinite(fringe)
        size = len(core) + np.count_nonzero(valid, axis=1)
        ranks: Days = np.searchsorted(core, fringe, side="left").astype(np.int64)
        position: Days = np.arange(fringe.shape[1], dtype=np.int64) + ranks
        unused = np.iinfo(np.int64).max
        position = np.where(valid, position, unused)
        return cls(np.append(core, np.inf), fringe, size, position)

    def below(self, value: Values) -> Values:
        """Per row: drawdowns strictly below `value`."""
        in_core = np.searchsorted(self.core[:-1], value, side="left")
        return in_core + np.count_nonzero(self.fringe < value[:, None], axis=1)

    def nth(self, rank: Days) -> Values:
        """Per row: the drawdown at 0-based `rank` in sorted order."""
        before = np.count_nonzero(self.position < rank[:, None], axis=1)
        hit = np.any(self.position == rank[:, None], axis=1)
        rows = np.arange(len(rank))
        from_fringe = self.fringe[rows, np.minimum(before, self.fringe.shape[1] - 1)]
        from_core = self.core[np.clip(rank - before, 0, len(self.core) - 1)]
        return np.where(hit, from_fringe, from_core)

    def deepest(self) -> Values:
        finite = np.where(np.isfinite(self.fringe), self.fringe, -np.inf)
        return np.maximum(self.core[-2] if len(self.core) > 1 else -np.inf, finite.max(axis=1))


def _maxima_before(closes: Closes, first: Days, shared: int) -> Values:
    """Per row: max(closes[first[r] : shared]), -inf when the row starts at `shared`."""
    begin = int(first.min())
    if begin == shared:
        return np.full(len(first), -np.inf)
    suffix_max = np.maximum.accumulate(closes[begin:shared][::-1])[::-1]
    return np.where(first < shared, suffix_max[np.minimum(first, shared - 1) - begin], -np.inf)


def _block(closes: Closes, first: Days, last: Days) -> Values:
    """Drawdown statistics of slices closes[first[r] : last[r] + 1] that all hold
    closes[latest start : earliest end + 1].

    Write S for the latest start and m_r for row r's maximum before S. From S on, row r's
    running maximum is max(m_r, R(j)), R the running maximum from S; once R reaches the
    largest m_r (at `joined`) every row has the same drawdowns up to the earliest end. That
    core is sorted once; each row adds its fringe: its days before `joined` and after the
    earliest end.
    """
    begin, shared, finish = int(first.min()), int(first.max()), int(last.min())
    head = _maxima_before(closes, first, shared)
    rising = np.maximum.accumulate(closes[shared : int(last.max()) + 1])
    joined = shared + int(np.searchsorted(rising[: finish - shared + 1], head.max(), "left"))
    core = 1.0 - closes[joined : finish + 1] / rising[joined - shared : finish - shared + 1]
    left = np.arange(begin, joined)
    inside = left >= first[:, None]
    left_peak = np.maximum.accumulate(np.where(inside, closes[left], -np.inf), axis=1)
    left_drawdowns = np.where(inside, 1.0 - closes[left] / left_peak, np.inf)
    right = np.arange(finish + 1, int(last.max()) + 1)
    right_peak = np.maximum(head[:, None], rising[right - shared])
    right_drawdowns = np.where(right <= last[:, None], 1.0 - closes[right] / right_peak, np.inf)
    fringe = np.concatenate((left_drawdowns, right_drawdowns), axis=1)
    merged = _Merged.of(np.sort(core), fringe)
    peak = np.maximum(head, rising[last - shared])
    today = 1.0 - closes[last] / peak
    median = (merged.nth((merged.size - 1) // 2) + merged.nth(merged.size // 2)) / 2.0
    stats = (peak, median, today, merged.below(today), merged.below(merged.deepest()))
    return np.stack(stats).astype(np.float64)


def _sliding(closes: Closes, plan: EvaluationPlan) -> _Drawdowns:
    """Dates trail from different starts: blocks of about sqrt(slice length) dates, each
    sharing one sorted core of drawdowns (`_block`); padded rows where slices do not overlap."""
    first, last = plan.trailing_start_index, plan.indices
    block = max(8, int(np.sqrt(float(np.median(last - first + 1)))))
    stats = np.empty((5, len(plan)), dtype=np.float64)
    for begin in range(0, len(plan), block):
        rows = slice(begin, begin + block)
        if int(first[rows].max()) <= int(last[rows].min()):
            stats[:, rows] = _block(closes, first[rows], last[rows])
        else:
            stats[:, rows] = _rows(closes, first[rows], last[rows])
    return _Drawdowns(*stats)


def _drawdowns(closes: Closes, plan: EvaluationPlan) -> _Drawdowns:
    starts = plan.trailing_start_index
    if bool(np.all(starts == starts[0])):
        return _expanding(closes, plan)
    return _sliding(closes, plan)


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
