"""Historical targets of the trend channel and record high models against the live `run`."""

import time
from collections.abc import Callable
from dataclasses import astuple
from datetime import date, timedelta

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.shared_kernel.date_range import DateRange
from app.valuation.domain.accuracy import (
    EvaluationPlan,
    HistoricalTargets,
    Values,
    evaluation_plan,
)
from app.valuation.domain.analysis_period import AnalysisPeriod, PeriodPreset
from app.valuation.domain.historical_targets.record_high import (
    _expanding,  # pyright: ignore[reportPrivateUsage]
    _sliding,  # pyright: ignore[reportPrivateUsage]
    historical_targets_record_high,
)
from app.valuation.domain.historical_targets.trend_channel import (
    historical_targets_trend_channel,
)
from app.valuation.domain.horizon import Horizon
from app.valuation.domain.model_result import ModelResult
from app.valuation.domain.models import record_high, trend_channel
from app.valuation.domain.models.record_high import RecordHighParams
from app.valuation.domain.models.trend_channel import TrendChannelParams
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.sell_window import SellWindow

type LiveRun = Callable[[PriceSeries, Horizon], ModelResult]

PERIODS = [
    AnalysisPeriod.of(PeriodPreset.THREE_YEARS),
    AnalysisPeriod.of(PeriodPreset.ONE_YEAR),
    AnalysisPeriod.of(PeriodPreset.MAX),
]
WINDOWS = [SellWindow.weeks(1), SellWindow.months(3), SellWindow.years(1)]
SAMPLE = 50
TOLERANCE = 1e-9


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


def _random_walk(count: int = 600, seed: int = 7) -> PriceSeries:
    steps = np.random.Generator(np.random.PCG64(seed)).normal(0.0003, 0.012, count)
    return PriceSeries.of(_weekdays(date(2023, 1, 2), count), 100.0 * np.exp(np.cumsum(steps)))


def _sampled(plan: EvaluationPlan) -> list[int]:
    """Every evaluation date of a short plan, else 50 spread over it plus the last."""
    if len(plan) <= SAMPLE:
        return list(range(len(plan)))
    return sorted({*np.linspace(0, len(plan) - 1, SAMPLE).astype(int).tolist(), len(plan) - 1})


def _live(
    series: PriceSeries, plan: EvaluationPlan, window: SellWindow, live: LiveRun, at: int
) -> tuple[float, float, float, float]:
    """The live model on evaluation date `at`'s trailing slice: low, fair, high, score."""
    index = int(plan.indices[at])
    start = int(plan.trailing_start_index[at])
    trailing = PriceSeries(series.dates[start : index + 1], series.closes[start : index + 1])
    horizon = Horizon.of(window, series.dates[index], float(series.closes[index]))
    result = live(trailing, horizon)
    nan = float("nan")
    score = nan if result.score is None else result.score
    if result.targets is None:
        return nan, nan, nan, score
    return result.targets.low, result.targets.fair, result.targets.high, score


def _assert_matches_live(
    series: PriceSeries,
    plan: EvaluationPlan,
    window: SellWindow,
    targets: HistoricalTargets,
    live: LiveRun,
) -> None:
    assert len(targets) == len(plan)
    assert targets.score is not None
    for at in _sampled(plan):
        expected = _live(series, plan, window, live, at)
        actual = (targets.low[at], targets.fair[at], targets.high[at], targets.score[at])
        np.testing.assert_allclose(
            actual, expected, rtol=TOLERANCE, atol=TOLERANCE, err_msg=f"evaluation date {at}"
        )


def _trend_live(params: TrendChannelParams) -> LiveRun:
    return lambda trailing, horizon: trend_channel.run(trailing, horizon, params, 250, _rng())


@pytest.mark.parametrize("period", PERIODS, ids=str)
@pytest.mark.parametrize("window", WINDOWS, ids=str)
def test_trend_channel_targets_equal_the_live_model_on_each_trailing_slice(
    period: AnalysisPeriod, window: SellWindow
) -> None:
    series = _random_walk()
    plan = evaluation_plan(series, period, window, trend_channel.HARD_FLOOR)
    params = TrendChannelParams(k=1.5)

    targets = historical_targets_trend_channel(series, plan, window, params, _rng())

    _assert_matches_live(series, plan, window, targets, _trend_live(params))


def _daily(start: date, closes: list[float]) -> PriceSeries:
    return PriceSeries.of([start + timedelta(days=i) for i in range(len(closes))], closes)


def test_trend_channel_extends_a_pure_exponential_to_each_window_end_with_no_width() -> None:
    # Ticket 08-02's series: 100 x e^(0.0002 d), one close per calendar day.
    series = _daily(date(2024, 1, 1), [100 * float(np.exp(0.0002 * d)) for d in range(400)])
    window = SellWindow.months(3)
    plan = evaluation_plan(series, AnalysisPeriod.of(PeriodPreset.MAX), window, 3)

    targets = historical_targets_trend_channel(series, plan, window, TrendChannelParams(), _rng())

    window_end_days = [
        (window.end_date(series.dates[int(i)]) - series.dates[0]).days for i in plan.indices
    ]
    extended = 100 * np.exp(0.0002 * np.array(window_end_days, dtype=np.float64))
    assert len(plan) > 300
    np.testing.assert_allclose(targets.fair, extended, rtol=1e-9)
    np.testing.assert_array_equal(targets.low, targets.fair)
    np.testing.assert_array_equal(targets.high, targets.fair)
    assert targets.score is not None
    assert not np.any(targets.score)


def _record_live(trailing: PriceSeries, horizon: Horizon) -> ModelResult:
    return record_high.run(trailing, horizon, RecordHighParams(), 250, _rng())


@pytest.mark.parametrize("period", PERIODS, ids=str)
@pytest.mark.parametrize("window", WINDOWS, ids=str)
def test_record_high_targets_equal_the_live_model_on_each_trailing_slice(
    period: AnalysisPeriod, window: SellWindow
) -> None:
    series = _random_walk()
    plan = evaluation_plan(series, period, window, record_high.HARD_FLOOR)

    targets = historical_targets_record_high(series, plan, window, RecordHighParams(), _rng())

    _assert_matches_live(series, plan, window, targets, _record_live)


SLIDING_START = date(2010, 1, 4)


def _sliding_walk(count: int, seed: int = 17) -> PriceSeries:
    steps = np.random.Generator(np.random.PCG64(seed)).normal(0.0003, 0.012, count)
    return PriceSeries.of(_weekdays(SLIDING_START, count), 100.0 * np.exp(np.cumsum(steps)))


def _falling(count: int, seed: int = 11) -> PriceSeries:
    """A long slide with a few rebounds: the running max stays far behind for years."""
    steps = np.random.Generator(np.random.PCG64(seed)).normal(-0.0008, 0.01, count)
    return PriceSeries.of(_weekdays(SLIDING_START, count), 100.0 * np.exp(np.cumsum(steps)))


def _stepped(count: int, seed: int = 13) -> PriceSeries:
    """Closes on a coarse grid: many equal closes, equal drawdowns and repeated records."""
    steps = np.random.Generator(np.random.PCG64(seed)).integers(-2, 3, count)
    return PriceSeries.of(
        _weekdays(SLIDING_START, count), (300.0 + np.cumsum(steps)).astype(np.float64)
    )


SLIDING_SERIES = {
    "walk": lambda: _sliding_walk(4_200),
    "falling": lambda: _falling(4_200),
    "stepped": lambda: _stepped(4_200),
}
# Every evaluation date trails from its own start: a fixed-length preset on a longer series
# and custom periods of a few months up to several years.
SLIDING_PERIODS = [
    AnalysisPeriod.of(PeriodPreset.TEN_YEARS),
    AnalysisPeriod.of(PeriodPreset.FIVE_YEARS),
    AnalysisPeriod.custom(DateRange(date(2012, 3, 1), date(2012, 6, 30))),
    AnalysisPeriod.custom(DateRange(date(2011, 1, 1), date(2016, 12, 31))),
]


@pytest.mark.parametrize("name", SLIDING_SERIES)
@pytest.mark.parametrize("period", SLIDING_PERIODS, ids=str)
@pytest.mark.parametrize("window", [SellWindow.weeks(1), SellWindow.years(1)], ids=str)
def test_record_high_targets_equal_the_live_model_on_sliding_trailing_periods(
    name: str, period: AnalysisPeriod, window: SellWindow
) -> None:
    series = SLIDING_SERIES[name]()
    plan = evaluation_plan(series, period, window, record_high.HARD_FLOOR)

    targets = historical_targets_record_high(series, plan, window, RecordHighParams(), _rng())

    assert len(np.unique(plan.trailing_start_index)) > 50
    _assert_matches_live(series, plan, window, targets, _record_live)


@given(
    closes=st.lists(st.integers(1, 6), min_size=30, max_size=120),
    length=st.integers(2, 60),
)
def test_record_high_equals_the_live_model_on_sampled_dates_of_a_short_custom_period(
    closes: list[int], length: int
) -> None:
    # Few distinct closes: ties in closes, records and drawdowns on every date.
    series = _daily(date(2026, 1, 1), [float(c) for c in closes])
    period = AnalysisPeriod.custom(
        DateRange(series.last_date - timedelta(days=length - 1), series.last_date)
    )
    window = SellWindow.weeks(1)
    plan = evaluation_plan(series, period, window, record_high.HARD_FLOOR)

    targets = historical_targets_record_high(series, plan, window, RecordHighParams(), _rng())

    _assert_matches_live(series, plan, window, targets, _record_live)


@pytest.mark.parametrize("name", SLIDING_SERIES)
@pytest.mark.parametrize("window", [SellWindow.weeks(1), SellWindow.years(1)], ids=str)
def test_record_high_single_pass_and_sliding_paths_agree_when_every_date_trails_from_one_start(
    name: str, window: SellWindow
) -> None:
    # Max gives every date the same start, the only plan both paths accept: their statistics
    # must then be identical, so a plan sliding by one day cannot jump when it stops sliding.
    series = SLIDING_SERIES[name]()
    plan = evaluation_plan(
        series, AnalysisPeriod.of(PeriodPreset.MAX), window, record_high.HARD_FLOOR
    )

    single, sliding = _expanding(series.closes, plan), _sliding(series.closes, plan)

    for one, other in zip(astuple(single), astuple(sliding), strict=True):
        np.testing.assert_array_equal(one, other)


def test_record_high_on_the_last_evaluation_date_matches_the_worked_five_close_example() -> None:
    # Ticket 08-07's yearly closes 2020..2024; a close on 2028-01-01 completes 2024's 4Y window.
    dates = [date(2020 + i, 1, 1) for i in range(5)] + [date(2028, 1, 1)]
    series = PriceSeries.of(dates, [100.0, 200.0, 150.0, 120.0, 146.41, 175.0])
    window = SellWindow.years(4)
    plan = evaluation_plan(series, AnalysisPeriod.of(PeriodPreset.MAX), window, 2)

    targets = historical_targets_record_high(series, plan, window, RecordHighParams(), _rng())

    assert plan.indices.tolist() == [1, 2, 3, 4]
    assert targets.score is not None
    last = (targets.fair[-1], targets.high[-1], targets.low[-1], targets.score[-1])
    assert [round(float(v), 4) for v in last] == [214.3589, 292.82, 160.7692, -50.0]


type Historical = Callable[[PriceSeries, EvaluationPlan, SellWindow], HistoricalTargets]

HISTORICAL: dict[str, tuple[Historical, int]] = {
    "trend_channel": (
        lambda s, p, w: historical_targets_trend_channel(s, p, w, TrendChannelParams(), _rng()),
        trend_channel.HARD_FLOOR,
    ),
    "record_high": (
        lambda s, p, w: historical_targets_record_high(s, p, w, RecordHighParams(), _rng()),
        record_high.HARD_FLOOR,
    ),
}
# Max trails every date from the first close; the custom ten days trail each date by ten days.
LOOK_AHEAD_PERIODS = [
    AnalysisPeriod.of(PeriodPreset.MAX),
    AnalysisPeriod.custom(DateRange(date(2026, 1, 21), date(2026, 1, 30))),
]


def _as_rows(targets: HistoricalTargets) -> list[Values]:
    assert targets.score is not None
    return [targets.low, targets.fair, targets.high, targets.score]


@pytest.mark.parametrize("model", HISTORICAL)
@pytest.mark.parametrize("period", LOOK_AHEAD_PERIODS, ids=str)
@given(
    closes=st.lists(st.floats(1.0, 1_000.0), min_size=40, max_size=70),
    changed=st.integers(0, 69),
    new_close=st.floats(1.0, 1_000.0),
)
def test_changing_a_close_changes_no_targets_of_earlier_evaluation_dates(
    model: str, period: AnalysisPeriod, closes: list[float], changed: int, new_close: float
) -> None:
    historical, hard_floor = HISTORICAL[model]
    window = SellWindow.weeks(1)
    series = _daily(date(2026, 1, 1), closes)
    altered = list(closes)
    altered[changed % len(closes)] = new_close
    plan = evaluation_plan(series, period, window, hard_floor)
    earlier = plan.indices < changed % len(closes)

    before = historical(series, plan, window)
    after = historical(_daily(date(2026, 1, 1), altered), plan, window)

    for row_before, row_after in zip(_as_rows(before), _as_rows(after), strict=True):
        np.testing.assert_array_equal(row_before[earlier], row_after[earlier])


def test_thirty_years_of_closes_take_both_models_well_inside_the_projection_budget() -> None:
    # Loose: ticket 09-04's P1 timing test is the binding one.
    series = _random_walk(count=7_800)
    window = SellWindow.years(5)
    plan = evaluation_plan(series, AnalysisPeriod.of(PeriodPreset.MAX), window, 3)

    started = time.perf_counter()
    historical_targets_trend_channel(series, plan, window, TrendChannelParams(), _rng())
    historical_targets_record_high(series, plan, window, RecordHighParams(), _rng())
    elapsed = time.perf_counter() - started

    assert len(plan) > 6_000
    assert elapsed < 0.3


@pytest.mark.parametrize("model", HISTORICAL)
def test_dates_below_the_hard_floor_have_no_targets_and_no_score_like_the_live_model(
    model: str,
) -> None:
    historical, _ = HISTORICAL[model]
    live = _record_live if model == "record_high" else _trend_live(TrendChannelParams())
    series = _daily(
        date(2026, 1, 1), [100.0, 104.0, 101.0, 99.0, 103.0, 102.0, 105.0, 104.0, 106.0]
    )
    window = SellWindow.weeks(1)
    plan = evaluation_plan(series, AnalysisPeriod.of(PeriodPreset.MAX), window, hard_floor=1)

    targets = historical(series, plan, window)

    assert targets.score is not None
    assert np.isnan(targets.fair[0])
    assert np.isnan(targets.score[0])
    _assert_matches_live(series, plan, window, targets, live)


def _near_flat(count: int = 7_800, wiggle: float = 1e-7, seed: int = 3) -> PriceSeries:
    """Closes of 100 with a relative wiggle of `wiggle`: residual spread far below 1e-6."""
    noise = np.random.Generator(np.random.PCG64(seed)).normal(0.0, wiggle, count)
    return PriceSeries.of(_weekdays(date(1996, 1, 1), count), 100.0 * np.exp(noise))


@pytest.mark.parametrize("wiggle", [0.0, 1e-7], ids=["flat", "near-flat"])
def test_a_thirty_year_flat_or_near_flat_series_takes_the_trend_channel_well_inside_budget(
    wiggle: float,
) -> None:
    # Before ticket 09-04 every date of such a series re-ran the live model: 7.5 s.
    series = _near_flat(wiggle=wiggle)
    window = SellWindow.years(5)
    plan = evaluation_plan(series, AnalysisPeriod.of(PeriodPreset.MAX), window, 3)

    started = time.perf_counter()
    historical_targets_trend_channel(series, plan, window, TrendChannelParams(), _rng())
    elapsed = time.perf_counter() - started

    assert len(plan) > 6_000
    assert elapsed < 0.1


@pytest.mark.parametrize("wiggle", [0.0, 1e-7, 1e-5], ids=["flat", "1e-7", "1e-5"])
@pytest.mark.parametrize("period", PERIODS, ids=str)
def test_trend_channel_on_a_near_flat_series_equals_the_live_model(
    wiggle: float, period: AnalysisPeriod
) -> None:
    series = _near_flat(count=600, wiggle=wiggle)
    window = SellWindow.months(3)
    plan = evaluation_plan(series, period, window, trend_channel.HARD_FLOOR)
    params = TrendChannelParams(k=1.5)

    targets = historical_targets_trend_channel(series, plan, window, params, _rng())

    # A log close carries ~1e-15 of rounding, so even the live score (residual / sigma x 50)
    # is only good to about 50 x 1e-13 / sigma here; the targets still match to 1e-9.
    score_tolerance = max(TOLERANCE, 50 * 1e-13 / wiggle) if wiggle else TOLERANCE
    assert targets.score is not None
    for at in _sampled(plan):
        low, fair, high, score = _live(series, plan, window, _trend_live(params), at)
        np.testing.assert_allclose(
            (targets.low[at], targets.fair[at], targets.high[at]),
            (low, fair, high),
            rtol=TOLERANCE,
            err_msg=f"evaluation date {at}",
        )
        np.testing.assert_allclose(targets.score[at], score, atol=score_tolerance)


def test_trend_channel_extends_a_thirty_year_exponential_quickly_with_no_width() -> None:
    days = _weekdays(date(1996, 1, 1), 7_800)
    offsets = np.array([(d - days[0]).days for d in days], dtype=np.float64)
    series = PriceSeries.of(days, 50.0 * np.exp(0.0002 * offsets))
    window = SellWindow.years(1)
    plan = evaluation_plan(series, AnalysisPeriod.of(PeriodPreset.MAX), window, 3)

    started = time.perf_counter()
    targets = historical_targets_trend_channel(series, plan, window, TrendChannelParams(), _rng())
    elapsed = time.perf_counter() - started

    np.testing.assert_array_equal(targets.high, targets.fair)
    assert targets.score is not None
    assert not np.any(targets.score)
    assert elapsed < 0.1


def test_trend_channel_on_a_series_that_turns_flat_equals_the_live_model() -> None:
    # Two years of a random walk, then two flat years: late one-year slices are exact fits
    # while their blocks' reference lines still lean on the walk.
    walk = _random_walk(count=520).closes
    closes = np.concatenate((walk, np.full(520, walk[-1])))
    series = PriceSeries.of(_weekdays(date(2020, 1, 6), len(closes)), closes)
    window = SellWindow.weeks(1)
    plan = evaluation_plan(series, AnalysisPeriod.of(PeriodPreset.ONE_YEAR), window, 3)
    params = TrendChannelParams()

    targets = historical_targets_trend_channel(series, plan, window, params, _rng())

    assert targets.score is not None
    assert np.count_nonzero(targets.score == 0) > 100
    _assert_matches_live(series, plan, window, targets, _trend_live(params))


@pytest.mark.parametrize("wiggle", [1e-3, 1e-5], ids=["1e-3", "1e-5"])
def test_trend_channel_score_on_a_long_low_volatility_series_stays_within_its_known_drift(
    wiggle: float,
) -> None:
    # 7,800 closes: the rolling sums run from block anchors, so the score no longer drifts with
    # the series length (6.9e-8 and 6.7e-5 points with sums from the series start).
    series = _near_flat(count=7_800, wiggle=wiggle)
    window = SellWindow.months(3)
    plan = evaluation_plan(series, AnalysisPeriod.of(PeriodPreset.ONE_YEAR), window, 250)
    params = TrendChannelParams()

    targets = historical_targets_trend_channel(series, plan, window, params, _rng())

    assert targets.score is not None
    worst = 0.0
    for at in _sampled(plan):
        _, _, _, score = _live(series, plan, window, _trend_live(params), at)
        worst = max(worst, abs(float(targets.score[at]) - score))
    # The live score itself is only good to about 50 x 1e-13 / sigma (see the near-flat test).
    assert worst < max(TOLERANCE, 50 * 1e-13 / wiggle)
