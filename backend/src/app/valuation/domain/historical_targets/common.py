"""Pieces the historical targets share: per-date calendar offsets and trailing-window sums."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from app.valuation.domain.accuracy import EvaluationPlan
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.sell_window import DAYS_PER_YEAR, SellWindow

type Days = NDArray[np.int64]
type Values = NDArray[np.float64]


def series_days(series: PriceSeries) -> Days:
    """Calendar days of each close after the series' first date."""
    dates = np.array(series.dates, dtype="datetime64[D]")
    return (dates - dates[0]).astype(np.int64)


def window_end_days(series: PriceSeries, plan: EvaluationPlan, window: SellWindow) -> Days:
    """Calendar days after the series' first date of each evaluation date's window end."""
    first = np.datetime64(series.dates[0], "D")
    ends = np.array(
        [window.end_date(series.dates[int(i)]) for i in plan.indices], dtype="datetime64[D]"
    )
    return (ends - first).astype(np.int64)


def horizon_years(days: Days, plan: EvaluationPlan, end_days: Days) -> Values:
    """Each evaluation date's horizon in years: calendar days to its window end / 365.25."""
    return (end_days - days[plan.indices]) / DAYS_PER_YEAR


def trailing_sum[T: (np.int64, np.float64)](values: NDArray[T], plan: EvaluationPlan) -> NDArray[T]:
    """sum(values[trailing_start : index + 1]) per evaluation date, from one cumulative sum.

    Each sum reads the cumulative sums at the date's trailing start and at the date itself, so
    a value after the date never enters it.
    """
    cumulative = np.concatenate((np.zeros(1, dtype=values.dtype), np.cumsum(values)))
    sums = cumulative[plan.indices + 1] - cumulative[plan.trailing_start_index]
    return np.asarray(sums, dtype=values.dtype)
