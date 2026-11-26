"""Technical indicators: Bollinger bands, RSI, 200-day distance, targets and score."""

from datetime import date, timedelta

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.horizon import Horizon
from app.valuation.domain.model_result import ModelId, ModelResult, ModelWarning
from app.valuation.domain.models.technical import (
    LONG_WINDOW_REASON,
    TechnicalParams,
    bollinger_bands,
    moving_average_distance,
    rsi,
    run,
)
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.sell_window import SellWindow

RNG = np.random.Generator(np.random.PCG64(0))


def _daily(closes: list[float], start: date = date(2025, 1, 1)) -> PriceSeries:
    return PriceSeries.of([start + timedelta(days=i) for i in range(len(closes))], closes)


def _run(series: PriceSeries, window: SellWindow, *, min_points: int = 200) -> ModelResult:
    horizon = Horizon.of(window, series.last_date, series.last_close)
    return run(series, horizon, TechnicalParams(), min_points, RNG)


def test_a_flat_series_collapses_the_bands_onto_the_price_and_scores_zero() -> None:
    result = _run(_daily([100.0] * 200), SellWindow.months(1))

    assert result.model is ModelId.TECHNICAL
    assert result.targets is not None
    assert round(result.targets.low, 4) == 100.0
    assert round(result.targets.fair, 4) == 100.0
    assert round(result.targets.high, 4) == 100.0
    assert result.score == 0
    assert result.warnings == ()


def _closes(values: list[float]) -> np.ndarray:
    return np.array(values, dtype=np.float64)


def test_bollinger_bands_use_the_population_sigma_of_the_last_closes() -> None:
    closes = _closes([50.0] * 30 + [99.0, 101.0] * 10)

    bands = bollinger_bands(closes, 20, 2.0)

    assert (bands.lower, bands.middle, bands.upper) == (98.0, 100.0, 102.0)
    assert bands.percent_b(101.0) == 0.75
    assert bands.percent_b(100.0) == 0.5


def test_short_window_targets_are_the_lower_middle_and_upper_band_on_the_last_day() -> None:
    closes = [100.0] * 180 + [99.0, 101.0] * 10
    series = _daily(closes)

    result = _run(series, SellWindow.months(1))

    assert result.targets is not None
    assert (result.targets.low, result.targets.fair, result.targets.high) == (98.0, 100.0, 102.0)


def test_wilder_rsi_of_ten_rises_and_four_falls_is_71_4286() -> None:
    steps = [1.0] * 10 + [-1.0] * 4
    closes = _closes(list(np.cumsum([100.0, *steps])))

    value = rsi(closes, 14)

    assert round(value, 4) == 71.4286
    assert round((value - 50) * 2.5, 4) == 53.5714


def test_wilder_rsi_smooths_changes_after_the_first_average() -> None:
    # First 14 changes: 7 rises, 7 falls of 1 (averages 0.5 / 0.5); then one rise of 2.
    steps = [1.0, -1.0] * 7 + [2.0]
    closes = _closes(list(np.cumsum([100.0, *steps])))

    # gain = (0.5 * 13 + 2) / 14, loss = 0.5 * 13 / 14: RS = 8.5 / 6.5.
    assert round(rsi(closes, 14), 4) == 56.6667


def test_rsi_is_50_when_flat_and_100_without_falls() -> None:
    assert rsi(_closes([100.0] * 15), 14) == 50.0
    assert rsi(_closes([100.0 + d for d in range(15)]), 14) == 100.0


def test_the_200_day_distance_compares_the_last_close_with_the_average() -> None:
    distance = moving_average_distance(_closes([100.0] * 199 + [120.0]), 200)

    assert round(distance, 6) == 0.198801
    assert round(distance / 0.2 * 100, 4) == 99.4006


def test_a_close_25_percent_above_the_average_caps_the_distance_subscore_at_100() -> None:
    # Flat at 100 for 199 days, then 125.6281 makes the 200-day average 100.1281 (+25.47 %).
    series = _daily([100.0] * 199 + [125.6281])

    result = _run(series, SellWindow.months(1))

    # Distance capped at 100; %B and RSI also at their caps (one jump above flat bands).
    assert result.score == 100.0


def test_the_distance_subscore_is_capped_before_the_three_are_averaged() -> None:
    # 100 closes at 1 then 100 at 100: the last close sits 98 % above the 200-day average
    # (uncapped 495), with flat bands (0) and an RSI of 100 (no falls: 100). Capped: 200 / 3;
    # without the cap the mean would be 198 and the final clamp would hide it as 100.
    result = _run(_daily([1.0] * 100 + [100.0] * 100), SellWindow.months(1))

    assert result.score == pytest.approx(200.0 / 3)


def test_too_few_closes_for_an_indicator_raise() -> None:
    with pytest.raises(InvalidValueError):
        rsi(_closes([100.0] * 14), 14)
    with pytest.raises(InvalidValueError):
        bollinger_bands(_closes([100.0] * 19), 20, 2.0)
    with pytest.raises(InvalidValueError):
        moving_average_distance(_closes([100.0] * 199), 200)


def test_a_window_over_3_months_gives_no_targets_but_keeps_the_score() -> None:
    series = _daily([100.0] * 199 + [120.0])

    result = _run(series, SellWindow.months(4))

    assert result.targets is None
    assert result.no_value_reason == LONG_WINDOW_REASON
    assert result.score is not None and result.score > 0


def test_150_closes_give_bollinger_targets_with_a_warning_and_no_score() -> None:
    result = _run(_daily([100.0] * 150), SellWindow.months(1))

    assert result.targets is not None
    assert result.score is None
    assert result.warnings == (ModelWarning.too_few_data(ModelId.TECHNICAL, have=150, need=200),)


def test_below_the_score_floor_the_warning_names_it_even_with_a_lower_min_points() -> None:
    result = _run(_daily([100.0] * 150), SellWindow.months(1), min_points=100)

    assert result.score is None
    assert result.warnings == (ModelWarning.too_few_data(ModelId.TECHNICAL, have=150, need=200),)


def test_fewer_closes_than_the_bollinger_length_give_no_value_with_the_reason() -> None:
    result = _run(_daily([100.0] * 19), SellWindow.months(1))

    assert result.targets is None
    assert result.score is None
    assert result.no_value_reason is not None
    assert "20 closes" in result.no_value_reason


def test_a_period_ending_early_judges_todays_close_with_the_periods_lookback() -> None:
    # The period: 200 flat closes at 100 (Jan 1 - Jul 19 2025). Today: 120 on Aug 1 2025.
    period = _daily([100.0] * 200)
    horizon = Horizon.of(SellWindow.months(1), date(2025, 8, 1), 120.0)

    result = run(period, horizon, TechnicalParams(), 200, RNG)

    # Indicators run on the period plus today's close: the 200-day average is
    # (199 x 100 + 120) / 200 = 100.1 (sub-score 99.4006), %B and RSI cap at 100, and the
    # bands cover the last 19 period closes and today.
    assert result.score is not None
    assert round(result.score, 4) == 99.8002
    assert result.targets is not None
    assert round(result.targets.fair, 4) == 101.0
    assert round(result.targets.high, 4) == round(101.0 + 2 * float(np.sqrt(19.0)), 4)


def test_a_period_ending_today_uses_todays_close_as_its_last_value() -> None:
    period = _daily([100.0] * 200)

    result = run(
        period,
        Horizon.of(SellWindow.months(1), period.last_date, 100.0),
        TechnicalParams(),
        200,
        RNG,
    )

    assert result.score == 0


def test_a_lower_band_at_or_below_zero_gives_no_targets() -> None:
    series = _daily([1.0, 1000.0] * 10)

    result = _run(series, SellWindow.weeks(1))

    assert result.targets is None
    assert result.no_value_reason is not None


@pytest.mark.parametrize(
    "params",
    [
        {"bollinger_length": 0},
        {"rsi_length": 0},
        {"moving_average_length": 0},
        {"bollinger_width": -1.0},
        {"bollinger_width": float("nan")},
    ],
)
def test_invalid_parameters_are_rejected(params: dict[str, float]) -> None:
    with pytest.raises(InvalidValueError):
        TechnicalParams(**params)  # pyright: ignore[reportArgumentType] - bad input on purpose


@given(
    closes=st.lists(st.floats(min_value=1.0, max_value=1000.0), min_size=1, max_size=260),
    months=st.integers(min_value=1, max_value=6),
)
def test_targets_are_ordered_the_score_in_range_and_the_result_repeatable(
    closes: list[float], months: int
) -> None:
    series = _daily(closes)

    first = _run(series, SellWindow.months(months))
    second = _run(series, SellWindow.months(months))

    assert first == second
    if first.targets is not None:
        assert first.targets.low <= first.targets.fair <= first.targets.high
    if first.score is not None:
        assert -100 <= first.score <= 100
