"""Accuracy scoring: evaluation dates, hit rate and median error on hand-worked series."""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.shared_kernel.date_range import DateRange
from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.accuracy import (
    HistoricalTargets,
    Measured,
    NotEnoughHistory,
    evaluation_plan,
    score_accuracy,
)
from app.valuation.domain.accuracy_check import consensus_historical_targets
from app.valuation.domain.analysis_period import AnalysisPeriod, PeriodPreset
from app.valuation.domain.consensus import ModelWeights
from app.valuation.domain.model_result import ModelId
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.sell_window import SellWindow

MAX = AnalysisPeriod.of(PeriodPreset.MAX)
ONE_WEEK = SellWindow.weeks(1)


def _weekdays(start: date, count: int) -> list[date]:
    days: list[date] = []
    day = start
    while len(days) < count:
        if day.weekday() < 5:
            days.append(day)
        day += timedelta(days=1)
    return days


def _two_weeks_of_weekdays() -> PriceSeries:
    """Mon 2026-01-05 ... Fri 2026-01-16, ten closes."""
    return PriceSeries.of(_weekdays(date(2026, 1, 5), 10), [100.0] * 10)


def test_max_period_evaluates_every_date_with_a_full_window_after_it() -> None:
    plan = evaluation_plan(_two_weeks_of_weekdays(), MAX, ONE_WEEK, hard_floor=1)

    assert plan.indices.tolist() == [0, 1, 2, 3, 4]
    assert plan.window_end_index.tolist() == [5, 6, 7, 8, 9]
    assert plan.trailing_start_index.tolist() == [0, 0, 0, 0, 0]


def test_a_custom_period_trails_each_date_by_its_length_in_calendar_days() -> None:
    three_days = AnalysisPeriod.custom(DateRange(date(2026, 1, 7), date(2026, 1, 9)))

    plan = evaluation_plan(_two_weeks_of_weekdays(), three_days, ONE_WEEK, hard_floor=1)

    # 2026-01-07, -08, -09 are indices 2, 3, 4; the 9th trails back to the 7th.
    assert plan.indices.tolist() == [2, 3, 4]
    assert plan.trailing_start_index.tolist() == [0, 1, 2]


def test_dates_whose_trailing_slice_is_below_the_hard_floor_are_skipped() -> None:
    three_days = AnalysisPeriod.custom(DateRange(date(2026, 1, 5), date(2026, 1, 7)))

    plan = evaluation_plan(_two_weeks_of_weekdays(), three_days, ONE_WEEK, hard_floor=2)

    # 2026-01-05 trails over 01-03..01-05: one close, below the floor of 2.
    assert plan.indices.tolist() == [1, 2]
    assert plan.trailing_start_index.tolist() == [0, 0]


def test_a_preset_period_trails_each_date_by_the_preset_ending_on_it() -> None:
    series = PriceSeries.of(_weekdays(date(2025, 1, 1), 270), [100.0] * 270)
    plan = evaluation_plan(series, AnalysisPeriod.of(PeriodPreset.SIX_MONTHS), ONE_WEEK, 1)
    dates = series.dates
    on_new_year = plan.indices.tolist().index(dates.index(date(2025, 12, 31)))

    # Six months ending on Wed 2025-12-31 start on Tue 2025-07-01.
    assert dates[int(plan.trailing_start_index[on_new_year])] == date(2025, 7, 1)


def _daily(start: date, closes: list[float]) -> PriceSeries:
    return PriceSeries.of([start + timedelta(days=i) for i in range(len(closes))], closes)


def _targets(high: list[float], fair: list[float]) -> HistoricalTargets:
    return HistoricalTargets(
        high=np.array(high), fair=np.array(fair), low=np.array(fair) * 0.9, score=None
    )


def _rising() -> PriceSeries:
    """Daily closes 100, 101, ..., 109 on 2026-01-01 ... 2026-01-10."""
    return _daily(date(2026, 1, 1), [100.0 + i for i in range(10)])


def _rising_targets() -> HistoricalTargets:
    # Evaluation dates 01-01, 01-02, 01-03 (closes 100, 101, 102); fair = close x 1.10.
    return _targets(high=[106.0, 109.0, 108.0], fair=[110.0, 111.1, 112.2])


def test_rising_series_scores_hit_rate_and_signed_median_error() -> None:
    series = _rising()
    plan = evaluation_plan(series, MAX, ONE_WEEK, hard_floor=1)

    result = score_accuracy(series, plan, _rising_targets(), min_samples=1)

    # Window maxima 107, 108, 109 against highs 106, 109, 108: two hits of three.
    # Window-end closes 107, 108, 109 against fair 110, 111.1, 112.2:
    # errors -0.027273, -0.027903, -0.028520.
    assert isinstance(result, Measured)
    assert result.samples == 3
    assert result.hit_rate == pytest.approx(2 / 3)
    assert result.median_error == pytest.approx(-0.027903, abs=1e-6)
    assert result.median_abs_error == pytest.approx(0.027903, abs=1e-6)


def test_fewer_samples_than_the_default_minimum_is_not_enough_history() -> None:
    series = _rising()
    plan = evaluation_plan(series, MAX, ONE_WEEK, hard_floor=1)

    assert score_accuracy(series, plan, _rising_targets()) == NotEnoughHistory(samples=3)


def _flat_nine_days(spike: bool) -> PriceSeries:
    """Flat 100 on 2026-01-01 ... 2026-01-09, optionally 120 on 2026-01-06."""
    closes = [100.0] * 9
    if spike:
        closes[5] = 120.0
    return _daily(date(2026, 1, 1), closes)


@pytest.mark.parametrize(("spike", "hit_rate"), [(True, 1.0), (False, 0.0)])
def test_one_spike_inside_every_window_reaches_the_high(spike: bool, hit_rate: float) -> None:
    series = _flat_nine_days(spike)
    plan = evaluation_plan(series, MAX, ONE_WEEK, hard_floor=1)
    # Evaluation dates 01-01 and 01-02; both windows hold 01-06 and end on a close of 100.
    targets = _targets(high=[110.0, 110.0], fair=[100.0, 100.0])

    result = score_accuracy(series, plan, targets, min_samples=1)

    assert result == Measured(
        hit_rate=hit_rate, median_error=0.0, median_abs_error=0.0, samples=2, min_samples=1
    )


def test_a_date_without_a_target_is_dropped_from_the_sample() -> None:
    series = _rising()
    plan = evaluation_plan(series, MAX, ONE_WEEK, hard_floor=1)
    # The miss on 01-02 has no high target, so only the two hits remain.
    targets = _targets(high=[106.0, float("nan"), 108.0], fair=[110.0, 111.1, 112.2])

    result = score_accuracy(series, plan, targets, min_samples=1)

    assert isinstance(result, Measured)
    assert result.samples == 2
    assert result.hit_rate == 1.0


@st.composite
def _scored(draw: st.DrawFn) -> tuple[PriceSeries, list[float], list[float]]:
    closes = draw(st.lists(st.floats(1.0, 1_000.0), min_size=9, max_size=60))
    series = _daily(date(2026, 1, 1), closes)
    count = len(evaluation_plan(series, MAX, ONE_WEEK, hard_floor=1))
    targets = st.lists(
        st.floats(1.0, 1_000.0) | st.just(float("nan")), min_size=count, max_size=count
    )
    return series, draw(targets), draw(targets)


@given(_scored())
def test_accuracy_stays_within_its_bounds(
    scored: tuple[PriceSeries, list[float], list[float]],
) -> None:
    series, high, fair = scored
    plan = evaluation_plan(series, MAX, ONE_WEEK, hard_floor=1)

    result = score_accuracy(series, plan, _targets(high, fair), min_samples=1)

    if isinstance(result, Measured):
        assert 0.0 <= result.hit_rate <= 1.0
        assert result.samples <= len(series)
        assert result.median_abs_error >= abs(result.median_error)
    else:
        assert result == NotEnoughHistory(samples=0, min_samples=1)


@given(_scored(), st.floats(1.0, 1_000.0))
def test_closes_after_the_last_window_do_not_change_the_result(
    scored: tuple[PriceSeries, list[float], list[float]], later_close: float
) -> None:
    series, high, fair = scored
    plan = evaluation_plan(series, MAX, ONE_WEEK, hard_floor=1)
    last_used = int(plan.window_end_index.max())
    changed = series.closes.copy()
    changed[last_used + 1 :] = later_close
    targets = _targets(high, fair)

    before = score_accuracy(series, plan, targets, min_samples=1)
    after = score_accuracy(PriceSeries.of(series.dates, changed), plan, targets, min_samples=1)

    assert before == after


@given(st.lists(st.floats(1.0, 1_000.0), min_size=9, max_size=80))
def test_hits_match_the_highest_close_in_each_window(closes: list[float]) -> None:
    series = _daily(date(2026, 1, 1), closes)
    plan = evaluation_plan(series, MAX, ONE_WEEK, hard_floor=1)
    # A high target exactly at the window's highest close is a hit; a hair above is a miss.
    window_highs = [
        max(closes[i + 1 : end + 1])
        for i, end in zip(plan.indices.tolist(), plan.window_end_index.tolist(), strict=True)
    ]
    fair = [100.0] * len(plan)

    reached = score_accuracy(series, plan, _targets(window_highs, fair), min_samples=1)
    missed = score_accuracy(
        series, plan, _targets([h * 1.000001 for h in window_highs], fair), min_samples=1
    )

    assert isinstance(reached, Measured)
    assert isinstance(missed, Measured)
    assert (reached.hit_rate, missed.hit_rate) == (1.0, 0.0)


@pytest.mark.parametrize("fair", [0.0, -110.0])
def test_a_fair_target_at_or_below_zero_is_refused(fair: float) -> None:
    series = _rising()
    plan = evaluation_plan(series, MAX, ONE_WEEK, hard_floor=1)

    with pytest.raises(InvalidValueError, match="fair targets must be above 0"):
        score_accuracy(
            series, plan, _targets(high=[106.0, 109.0, 108.0], fair=[110.0, fair, 112.2])
        )


def test_a_plan_made_for_a_longer_series_is_refused() -> None:
    plan = evaluation_plan(_rising(), MAX, ONE_WEEK, hard_floor=1)
    shorter = PriceSeries(_rising().dates[:5], _rising().closes[:5])

    with pytest.raises(InvalidValueError, match="evaluation plan does not fit the series"):
        score_accuracy(shorter, plan, _rising_targets())


def _from_highs(high: list[float]) -> HistoricalTargets:
    """Low, fair and high from one list: low = high - 20, fair = high - 10."""
    values = np.array(high)
    return HistoricalTargets(high=values, fair=values - 10, low=values - 20)


def test_the_consensus_of_historical_targets_averages_and_reweights_per_date() -> None:
    nan = float("nan")
    per_model = {
        ModelId.TREND_CHANNEL: _from_highs([100.0, 110.0]),
        ModelId.RECORD_HIGH: _from_highs([120.0, nan]),
    }

    agreed = consensus_historical_targets(per_model, ModelWeights())

    # Equal weights: date 0 is the mean of 100 and 120; date 1 has only the trend channel.
    assert agreed.high.tolist() == [110.0, 110.0]
    assert agreed.fair.tolist() == [100.0, 100.0]
    assert agreed.low.tolist() == [90.0, 90.0]


def test_the_consensus_leaves_out_zero_weights_and_dates_no_model_covers() -> None:
    nan = float("nan")
    per_model = {
        ModelId.TREND_CHANNEL: _from_highs([100.0, nan, 100.0]),
        ModelId.MONTE_CARLO: _from_highs([200.0, nan, 400.0]),
        ModelId.RECORD_HIGH: _from_highs([900.0, nan, 900.0]),
    }
    weights = ModelWeights(
        {
            ModelId.TREND_CHANNEL: Decimal("1.0"),
            ModelId.MONTE_CARLO: Decimal("3.0"),
            ModelId.RECORD_HIGH: Decimal("0.0"),
        }
    )

    agreed = consensus_historical_targets(per_model, weights)

    # Weights 1 and 3: (100 + 3 x 200) / 4 = 175 and (100 + 3 x 400) / 4 = 325.
    assert agreed.high[0] == 175.0
    assert np.isnan(agreed.high[1]) and np.isnan(agreed.fair[1]) and np.isnan(agreed.low[1])
    assert agreed.high[2] == 325.0
    assert agreed.score is None


def test_the_consensus_of_no_models_has_no_targets() -> None:
    with pytest.raises(InvalidValueError, match="at least one model"):
        consensus_historical_targets({}, ModelWeights())


def test_the_applied_minimum_sample_count_travels_with_the_result() -> None:
    series = _rising()
    plan = evaluation_plan(series, MAX, ONE_WEEK, hard_floor=1)

    short = score_accuracy(series, plan, _rising_targets(), min_samples=5)
    measured = score_accuracy(series, plan, _rising_targets(), min_samples=2)

    assert isinstance(short, NotEnoughHistory)
    assert short.min_samples == 5
    assert isinstance(measured, Measured)
    assert measured.min_samples == 2
