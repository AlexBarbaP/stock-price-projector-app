"""Log-linear trend channel: fit, channel, score, warnings and hard floor."""

import math
from datetime import date, timedelta

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.horizon import Horizon
from app.valuation.domain.model_result import ModelId, ModelResult, ModelWarning
from app.valuation.domain.models.trend_channel import TrendChannelParams, run
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.sell_window import SellWindow


def _rng() -> np.random.Generator:
    return np.random.Generator(np.random.PCG64(0))


def _daily(start: date, closes: list[float]) -> PriceSeries:
    return PriceSeries.of([start + timedelta(days=i) for i in range(len(closes))], closes)


def _run(
    series: PriceSeries, window: SellWindow, *, k: float = 1.0, min_points: int = 250
) -> ModelResult:
    horizon = Horizon.of(window, series.last_date, series.last_close)
    return run(series, horizon, TrendChannelParams(k=k), min_points, _rng())


def test_a_pure_exponential_extends_the_series_with_a_zero_width_channel() -> None:
    closes = [100 * float(np.exp(0.0002 * d)) for d in range(1000)]
    result = _run(_daily(date(2024, 1, 1), closes), SellWindow.weeks(10))

    assert result.model is ModelId.TREND_CHANNEL
    assert result.targets is not None
    assert round(closes[-1], 4) == 122.1159
    assert round(result.targets.fair, 4) == 123.8375
    assert round(result.targets.low, 4) == 123.8375
    assert round(result.targets.high, 4) == 123.8375
    assert result.score == 0
    assert result.warnings == ()


# 110.5171, 90.4837, 90.4837, 110.5171 at full precision: residuals of exactly +/-0.1.
RESIDUAL_CLOSES = [100 * math.exp(r) for r in (0.1, -0.1, -0.1, 0.1)]


def test_the_channel_is_k_sigmas_of_the_residuals_around_the_trend() -> None:
    series = _daily(date(2026, 1, 5), RESIDUAL_CLOSES)

    result = _run(series, SellWindow.weeks(1), k=1.0)

    assert result.targets is not None
    assert round(result.targets.fair, 4) == 100.0
    assert round(result.targets.low, 4) == 90.4837
    assert round(result.targets.high, 4) == 110.5171
    assert result.score == pytest.approx(50, abs=1e-3)


def test_a_wider_k_widens_the_channel_but_keeps_fair_and_score() -> None:
    series = _daily(date(2026, 1, 5), RESIDUAL_CLOSES)

    result = _run(series, SellWindow.weeks(1), k=2.0)

    assert result.targets is not None
    assert round(result.targets.fair, 4) == 100.0
    assert round(result.targets.low, 4) == 81.8731
    assert round(result.targets.high, 4) == 122.1403
    assert result.score == pytest.approx(50, abs=1e-3)


def test_a_period_ending_early_scores_todays_close_not_the_periods_last_close() -> None:
    # The period holds 100..108 (Jan 1-9); today's close is 200 on Jan 10, far above the trend.
    period = _daily(date(2026, 1, 1), [100.0 + d for d in range(9)])
    horizon = Horizon.of(SellWindow.weeks(1), date(2026, 1, 10), 200.0)

    result = run(period, horizon, TrendChannelParams(), 250, _rng())

    assert result.score == 100


def test_a_perfect_fit_with_todays_close_far_off_the_trend_scores_the_cap() -> None:
    # An exact exponential has no spread (sigma 0); any real distance from it is beyond 1 sigma.
    closes = [100 * float(np.exp(0.0002 * d)) for d in range(1000)]
    period = _daily(date(2024, 1, 1), closes)
    last = period.last_date
    above = run(
        period, Horizon.of(SellWindow.weeks(1), last, 150.0), TrendChannelParams(), 250, _rng()
    )
    below = run(
        period, Horizon.of(SellWindow.weeks(1), last, 80.0), TrendChannelParams(), 250, _rng()
    )

    assert above.score == 100
    assert below.score == -100
    assert above.targets is not None
    assert round(above.targets.low, 4) == round(above.targets.high, 4)


def test_todays_close_on_the_extrapolated_trend_scores_zero() -> None:
    # Flat 100 trend fitted on Jan 5-8 (last close +0.1 sigma above it); today's close sits on it.
    period = _daily(date(2026, 1, 5), RESIDUAL_CLOSES)
    horizon = Horizon.of(SellWindow.weeks(1), date(2026, 1, 12), 100.0)

    result = run(period, horizon, TrendChannelParams(), 250, _rng())

    assert result.score == pytest.approx(0, abs=1e-6)
    assert result.targets is not None
    assert round(result.targets.fair, 4) == 100.0


def test_fewer_closes_than_the_minimum_still_give_targets_with_a_warning() -> None:
    closes = [100.0 + (d % 7) for d in range(100)]

    result = _run(_daily(date(2025, 1, 1), closes), SellWindow.months(3), min_points=250)

    assert result.targets is not None
    assert result.score is not None
    assert result.warnings == (
        ModelWarning.too_few_data(ModelId.TREND_CHANNEL, have=100, need=250),
    )


def test_below_the_hard_floor_there_is_no_value_with_the_reason() -> None:
    result = _run(_daily(date(2025, 1, 1), [100.0, 101.0]), SellWindow.months(1))

    assert result.targets is None
    assert result.score is None
    assert result.no_value_reason is not None
    assert result.no_value_reason == (
        "The trend channel needs at least 3 closes; the period holds 2."
    )
    assert result.warnings == (ModelWarning.too_few_data(ModelId.TREND_CHANNEL, have=2, need=250),)


def test_a_trend_that_leaves_the_float_range_gives_no_value() -> None:
    series = _daily(date(2025, 1, 1), [1.0, 100.0, 10_000.0])

    result = _run(series, SellWindow.years(5))

    assert result.targets is None
    assert result.no_value_reason == "The trend runs out of range by the end of the sell window."
    assert result.score == 0  # an exact fit with today on the trend
    assert result.warnings == (ModelWarning.too_few_data(ModelId.TREND_CHANNEL, have=3, need=250),)


def test_k_must_be_finite_and_not_negative() -> None:
    for k in (-0.5, math.inf, math.nan):
        with pytest.raises(InvalidValueError):
            TrendChannelParams(k=k)


@st.composite
def _series(draw: st.DrawFn) -> PriceSeries:
    size = draw(st.integers(min_value=3, max_value=60))
    gaps = draw(st.lists(st.integers(1, 10), min_size=size - 1, max_size=size - 1))
    closes = draw(st.lists(st.floats(0.01, 1e6, allow_nan=False), min_size=size, max_size=size))
    days = np.concatenate(([0], np.cumsum(gaps)))
    start = date(2020, 1, 1)
    return PriceSeries.of([start + timedelta(days=int(d)) for d in days], closes)


_WINDOWS = st.one_of(
    st.integers(1, 260).map(SellWindow.weeks),
    st.integers(1, 60).map(SellWindow.months),
    st.integers(1, 5).map(SellWindow.years),
)


@given(series=_series(), window=_WINDOWS, k=st.floats(0, 5))
def test_targets_are_ordered_and_the_score_bounded_and_repeatable(
    series: PriceSeries, window: SellWindow, k: float
) -> None:
    first = _run(series, window, k=k)
    second = _run(series, window, k=k)

    assert first == second
    assert first.score is not None
    assert -100 <= first.score <= 100
    if first.targets is not None:
        assert first.targets.low <= first.targets.fair <= first.targets.high
