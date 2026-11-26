"""Technical historical targets: rolling Bollinger bands and score, equal to the live model."""

import math
from datetime import date, timedelta

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.valuation.domain.accuracy import HistoricalTargets, NotApplicable, evaluation_plan
from app.valuation.domain.analysis_period import AnalysisPeriod, PeriodPreset
from app.valuation.domain.historical_targets.technical import historical_targets_technical
from app.valuation.domain.horizon import Horizon
from app.valuation.domain.models.technical import LONG_WINDOW_REASON, TechnicalParams, run
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.sell_window import SellWindow

MAX = AnalysisPeriod.of(PeriodPreset.MAX)
ONE_YEAR = AnalysisPeriod.of(PeriodPreset.ONE_YEAR)
ONE_MONTH = SellWindow.months(1)
PARAMS = TechnicalParams()


def _rng() -> np.random.Generator:
    return np.random.Generator(np.random.PCG64(0))


def _weekdays(start: date, count: int) -> list[date]:
    days: list[date] = []
    day = start
    while len(days) < count:
        if day.weekday() < 5:
            days.append(day)
        day += timedelta(days=1)
    return days


def _seeded_series(count: int = 600, seed: int = 11) -> PriceSeries:
    rng = np.random.default_rng(seed)
    log_returns = rng.normal(0.0003, 0.015, count - 1)
    closes = 60.0 * np.exp(np.concatenate(([0.0], np.cumsum(log_returns))))
    return PriceSeries.of(_weekdays(date(2022, 1, 3), count), closes)


def _historical(
    series: PriceSeries, period: AnalysisPeriod, window: SellWindow = ONE_MONTH
) -> HistoricalTargets | NotApplicable:
    plan = evaluation_plan(series, period, window, hard_floor=1)
    return historical_targets_technical(series, plan, window, PARAMS, _rng())


def _nan_or(value: float | None) -> float:
    return math.nan if value is None else value


@pytest.mark.parametrize("period", [MAX, ONE_YEAR], ids=["max", "1y"])
def test_every_date_equals_the_live_model_on_its_trailing_slice(period: AnalysisPeriod) -> None:
    series = _seeded_series()
    plan = evaluation_plan(series, period, ONE_MONTH, hard_floor=1)
    targets = historical_targets_technical(series, plan, ONE_MONTH, PARAMS, _rng())
    assert isinstance(targets, HistoricalTargets)
    assert targets.score is not None
    seen_targets = seen_scores = 0

    for j, index in enumerate(int(i) for i in plan.indices):
        start = int(plan.trailing_start_index[j])
        trailing = PriceSeries(series.dates[start : index + 1], series.closes[start : index + 1])
        horizon = Horizon.of(ONE_MONTH, series.dates[index], float(series.closes[index]))
        live = run(trailing, horizon, PARAMS, 200, _rng())
        expected = (
            (math.nan,) * 3
            if live.targets is None
            else (live.targets.low, live.targets.fair, live.targets.high)
        )
        got = (targets.low[j], targets.fair[j], targets.high[j])
        np.testing.assert_allclose(got, expected, rtol=0, atol=1e-9, equal_nan=True)
        np.testing.assert_allclose(
            targets.score[j], _nan_or(live.score), rtol=0, atol=1e-9, equal_nan=True
        )
        seen_targets += live.targets is not None
        seen_scores += live.score is not None

    assert 0 < seen_targets < len(plan) or period is ONE_YEAR
    assert seen_scores > 0


def test_windows_over_three_months_have_no_targets() -> None:
    result = _historical(_seeded_series(), MAX, SellWindow.months(4))

    assert result == NotApplicable(LONG_WINDOW_REASON)
    assert LONG_WINDOW_REASON == "No targets for windows over 3 months"


@settings(max_examples=25, deadline=None)
@given(
    cut=st.integers(min_value=0, max_value=10_000),
    later=st.lists(
        st.floats(min_value=1.0, max_value=1000.0, allow_nan=False), min_size=1, max_size=40
    ),
)
def test_a_dates_targets_use_no_close_after_it(cut: int, later: list[float]) -> None:
    series = _seeded_series(count=300)
    plan = evaluation_plan(series, ONE_YEAR, ONE_MONTH, hard_floor=1)
    kept = cut % len(plan) + 1
    last = int(plan.indices[kept - 1])
    changed_closes = series.closes.copy()
    tail = changed_closes[last + 1 :]
    tail[:] = np.resize(np.array(later), len(tail))
    changed = PriceSeries.of(series.dates, changed_closes)

    before = historical_targets_technical(series, plan, ONE_MONTH, PARAMS, _rng())
    after = historical_targets_technical(changed, plan, ONE_MONTH, PARAMS, _rng())

    assert isinstance(before, HistoricalTargets)
    assert isinstance(after, HistoricalTargets)
    assert before.score is not None
    assert after.score is not None
    pairs = ((before.low, after.low), (before.fair, after.fair), (before.high, after.high))
    for a, b in (*pairs, (before.score, after.score)):
        np.testing.assert_array_equal(a[:kept], b[:kept])


def test_a_series_shorter_than_the_rsi_length_has_no_targets_and_no_score() -> None:
    series = _seeded_series(count=10)

    targets = _historical(series, MAX, SellWindow.weeks(1))

    assert isinstance(targets, HistoricalTargets)
    assert len(targets) > 0
    assert np.all(np.isnan(targets.fair))
    assert targets.score is not None and np.all(np.isnan(targets.score))
