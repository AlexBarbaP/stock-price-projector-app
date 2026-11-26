"""Monte Carlo (GBM) model: percentiles of the terminal price, touch probability, no score."""

import math
import time
from datetime import date, timedelta

import numpy as np
import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.horizon import Horizon
from app.valuation.domain.model_result import ModelId, ModelResult, ModelWarning
from app.valuation.domain.models.monte_carlo import MonteCarloParams, run
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.sell_window import SellWindow

FRIDAY = date(2026, 11, 20)


def _weekdays_ending(last: date, count: int) -> list[date]:
    days: list[date] = []
    day = last
    while len(days) < count:
        if day.weekday() < 5:
            days.append(day)
        day -= timedelta(days=1)
    return days[::-1]


def _series(closes: list[float], last: date = FRIDAY) -> PriceSeries:
    return PriceSeries.of(_weekdays_ending(last, len(closes)), closes)


def _run(
    series: PriceSeries,
    window: SellWindow,
    *,
    seed: int = 0,
    paths: int = 10_000,
    min_points: int = 60,
) -> ModelResult:
    horizon = Horizon.of(window, series.last_date, series.last_close)
    return run(series, horizon, MonteCarloParams(paths=paths), min_points, _rng(seed))


def _rng(seed: int) -> np.random.Generator:
    return np.random.Generator(np.random.PCG64(seed))


def test_zero_volatility_puts_every_percentile_on_the_drift_path() -> None:
    closes = [100 * math.exp(0.001 * (i - 119)) for i in range(120)]

    result = _run(_series(closes), SellWindow.weeks(2))

    assert result.model is ModelId.MONTE_CARLO
    assert result.targets is not None
    assert round(result.targets.low, 4) == 101.0050
    assert round(result.targets.fair, 4) == 101.0050
    assert round(result.targets.high, 4) == 101.0050
    assert result.touch_probability == 1.0
    assert result.score is None
    assert result.warnings == ()


def _volatile(count: int, seed: int = 7) -> list[float]:
    shocks = np.random.Generator(np.random.PCG64(seed)).normal(0.0003, 0.012, count)
    return [float(v) for v in 100 * np.exp(np.cumsum(shocks))]


VOLATILE = _series(_volatile(300))


@settings(max_examples=25, deadline=None)
@given(seed=st.integers(0, 2**64 - 1), other=st.integers(0, 2**64 - 1))
def test_the_same_seed_repeats_exactly_and_another_seed_differs(seed: int, other: int) -> None:
    assume(seed != other)

    first = _run(VOLATILE, SellWindow.months(3), seed=seed, paths=500)
    again = _run(VOLATILE, SellWindow.months(3), seed=seed, paths=500)
    different = _run(VOLATILE, SellWindow.months(3), seed=other, paths=500)

    assert first == again
    assert different != first


@settings(max_examples=60, deadline=None)
@given(
    log_returns=st.lists(
        st.floats(-0.2, 0.2, allow_nan=False, allow_infinity=False), min_size=2, max_size=80
    ),
    weeks=st.integers(1, 260),
    seed=st.integers(0, 2**32),
)
def test_targets_are_ordered_and_the_touch_probability_is_a_share(
    log_returns: list[float], weeks: int, seed: int
) -> None:
    closes = [float(v) for v in 100 * np.exp(np.cumsum([0.0, *log_returns]))]

    result = _run(_series(closes), SellWindow.weeks(weeks), seed=seed, paths=200)

    assert result.score is None
    if result.targets is None:
        assert result.touch_probability is None
        return
    assert result.targets.low <= result.targets.fair <= result.targets.high
    assert result.touch_probability is not None
    assert 0.0 <= result.touch_probability <= 1.0


def test_below_the_minimum_it_warns_and_below_three_closes_it_has_no_value() -> None:
    warned = _run(_series(_volatile(40)), SellWindow.months(1), paths=100)
    too_few = _run(_series([100.0, 101.0]), SellWindow.months(1), paths=100)

    assert warned.targets is not None
    assert warned.warnings == (ModelWarning.too_few_data(ModelId.MONTE_CARLO, have=40, need=60),)
    assert too_few.targets is None
    assert too_few.touch_probability is None
    assert too_few.no_value_reason == "Monte Carlo needs at least 3 closes; the period holds 2."
    assert too_few.score is None


def test_paths_start_from_todays_close_when_the_period_ends_earlier() -> None:
    period = _series([100 * math.exp(0.001 * i) for i in range(120)], last=date(2026, 6, 5))
    horizon = Horizon.of(SellWindow.weeks(2), FRIDAY, 50.0)

    result = run(period, horizon, MonteCarloParams(paths=100), 60, _rng(0))

    assert result.targets is not None
    # Ten weekday steps of 0.001 from today's 50, not from the period's last close.
    assert round(result.targets.fair, 4) == 50.5025


def test_paths_outside_one_to_a_hundred_thousand_are_rejected() -> None:
    with pytest.raises(InvalidValueError):
        MonteCarloParams(paths=0)
    with pytest.raises(InvalidValueError):
        MonteCarloParams(paths=100_001)


def test_ten_thousand_paths_over_the_longest_window_run_well_inside_a_second() -> None:
    series = _series(_volatile(2520))
    durations: list[float] = []
    result = _run(series, SellWindow.years(5))  # warm-up
    for _ in range(3):  # the best of three: one slow run under machine load proves nothing
        started = time.perf_counter()
        result = _run(series, SellWindow.years(5))
        durations.append(time.perf_counter() - started)

    assert min(durations) < 1.0
    assert result.targets is not None
