"""Record high / drawdown model: growth, targets, drawdown score, warnings and hard floor."""

from datetime import date, timedelta

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.valuation.domain.horizon import Horizon
from app.valuation.domain.model_result import ModelId, ModelResult, ModelWarning
from app.valuation.domain.models.record_high import RecordHighParams, run
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.sell_window import SellWindow

RNG = np.random.Generator(np.random.PCG64(0))

YEARLY_DATES = [date(2020 + i, 1, 1) for i in range(5)]
YEARLY_CLOSES = [100.0, 200.0, 150.0, 120.0, 146.41]


def _run(series: PriceSeries, window: SellWindow, *, min_points: int = 250) -> ModelResult:
    horizon = Horizon.of(window, series.last_date, series.last_close)
    return run(series, horizon, RecordHighParams(), min_points, RNG)


def test_fair_and_high_grow_at_the_period_growth_rate_and_low_takes_the_median_drawdown() -> None:
    series = PriceSeries.of(YEARLY_DATES, YEARLY_CLOSES)

    result = _run(series, SellWindow.years(4), min_points=2)

    assert result.model is ModelId.RECORD_HIGH
    assert result.targets is not None
    assert round(result.targets.fair, 4) == 214.3589
    assert round(result.targets.high, 4) == 292.8200
    assert round(result.targets.low, 4) == 160.7692
    assert result.score == pytest.approx(-50)
    assert result.warnings == ()


def _daily(start: date, closes: list[float]) -> PriceSeries:
    return PriceSeries.of([start + timedelta(days=i) for i in range(len(closes))], closes)


def test_a_series_never_below_its_running_maximum_has_low_at_fair_and_scores_plus_100() -> None:
    series = _daily(date(2025, 1, 1), [100.0, 101.0, 101.0, 103.0, 110.0])

    result = _run(series, SellWindow.months(1), min_points=2)

    assert result.targets is not None
    assert result.targets.low == result.targets.fair
    assert result.score == 100


def test_a_last_close_at_the_deepest_drawdown_scores_minus_100() -> None:
    series = _daily(date(2025, 1, 1), [100.0, 120.0, 110.0, 115.0, 90.0])

    result = _run(series, SellWindow.months(1), min_points=2)

    assert result.score == -100


def test_too_few_closes_still_give_targets_with_a_too_few_data_warning() -> None:
    closes = [100.0 * (1 + 0.001 * (i % 7)) for i in range(100)]
    series = _daily(date(2025, 1, 1), closes)

    result = _run(series, SellWindow.months(3), min_points=250)

    assert result.targets is not None
    assert result.score is not None
    assert result.warnings == (ModelWarning.too_few_data(ModelId.RECORD_HIGH, have=100, need=250),)


def test_one_close_gives_no_value_with_the_reason() -> None:
    series = PriceSeries.of([date(2025, 1, 1)], [100.0])

    result = _run(series, SellWindow.months(1), min_points=250)

    assert result.targets is None
    assert result.score is None
    assert result.no_value_reason is not None
    assert "2 closes" in result.no_value_reason


def test_fair_grows_from_todays_price_when_the_period_ends_before_the_last_price_date() -> None:
    period = PriceSeries.of(YEARLY_DATES, YEARLY_CLOSES)
    horizon = Horizon.of(SellWindow.years(4), date(2024, 1, 1), 160.0)

    result = run(period, horizon, RecordHighParams(), 2, RNG)

    assert result.targets is not None
    # 160 x 1.1^4 = 234.256; the record high of 200 still grows to 292.82.
    assert round(result.targets.fair, 4) == 234.2560
    assert round(result.targets.high, 4) == 292.8200
    # Today's drawdown 0.2: below it the days at 0, 0 (two records); below the deepest 0.4,
    # four days: F = 2 / 4.
    assert result.score == pytest.approx(0)


def test_todays_price_above_the_period_record_counts_as_the_record() -> None:
    period = PriceSeries.of(YEARLY_DATES, YEARLY_CLOSES)
    horizon = Horizon.of(SellWindow.years(4), date(2024, 1, 1), 250.0)

    result = run(period, horizon, RecordHighParams(), 2, RNG)

    assert result.targets is not None
    assert round(result.targets.fair, 4) == 366.0250
    assert result.targets.high == result.targets.fair
    assert result.score == 100


def test_a_growth_rate_that_leaves_the_float_range_gives_no_value_but_keeps_the_score() -> None:
    series = _daily(date(2025, 1, 1), [0.01, 1_000_000.0])

    result = _run(series, SellWindow.years(5), min_points=2)

    assert result.targets is None
    assert result.no_value_reason == (
        "The growth rate runs out of range by the end of the sell window."
    )
    assert result.score == 100
    assert result.warnings == ()


@given(
    closes=st.lists(
        st.floats(min_value=0.01, max_value=1e6, allow_nan=False, allow_infinity=False),
        min_size=1,
        max_size=60,
    ),
    weeks=st.integers(min_value=1, max_value=260),
    today=st.floats(min_value=0.01, max_value=1e6, allow_nan=False, allow_infinity=False),
)
@pytest.mark.parametrize("extra_days", [0, 5])
def test_targets_are_ordered_score_in_range_and_repeatable(
    closes: list[float], weeks: int, today: float, extra_days: int
) -> None:
    # Today's close may differ from the period's last close, and come after its last date.
    series = _daily(date(2020, 1, 1), closes)
    horizon = Horizon.of(SellWindow.weeks(weeks), series.last_date + timedelta(extra_days), today)

    first = run(series, horizon, RecordHighParams(), 250, RNG)
    second = run(series, horizon, RecordHighParams(), 250, RNG)

    assert first == second
    if first.targets is not None:
        assert first.targets.low <= first.targets.fair <= first.targets.high
    if first.score is not None:
        assert -100 <= first.score <= 100
