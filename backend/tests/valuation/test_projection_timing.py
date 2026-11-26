"""P1: a live projection finishes in under 1 s on a 30-year series (spec 08, Grill Decision 21).

`ProjectSymbol` over the Max period and the longest sell window (5 years), all four models,
the default 10,000 Monte Carlo paths, with in-memory fakes for prices, settings and cache.
Since spec 09 the projection includes the accuracy check of all four models and of the target
source (every evaluation date, Monte Carlo included: no weekly stride was needed). Ticket 09-06
adds periods whose trailing slices start on different days (10Y and long custom periods). Spec 11
adds its own timed calls through `tests.valuation.projection_timing`.
"""

from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from app.shared_kernel.date_range import DateRange
from app.valuation.application.results import AccuracyStatus, Projection
from app.valuation.domain.analysis_period import AnalysisPeriod, PeriodPreset
from app.valuation.domain.model_result import ModelId
from app.valuation.domain.models.monte_carlo import MAX_PATHS, MonteCarloParams
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.sell_window import SellWindow
from app.valuation.domain.valuation_settings import ModelParameters, ValuationSettings
from tests.valuation.projection_timing import (
    LONGEST_WINDOW,
    MAX_PERIOD,
    P1_BUDGET_SECONDS,
    fake_daily_series,
    record_timing,
    time_projection,
)


def _assert_accuracy_of_every_model(projection: Projection) -> None:
    """Measured for the models with targets; technical is not applicable past 3 months."""
    statuses = {m.model: m.accuracy and m.accuracy.status for m in projection.models}
    assert statuses == {
        ModelId.TREND_CHANNEL: AccuracyStatus.MEASURED,
        ModelId.MONTE_CARLO: AccuracyStatus.MEASURED,
        ModelId.RECORD_HIGH: AccuracyStatus.MEASURED,
        ModelId.TECHNICAL: AccuracyStatus.NOT_APPLICABLE,
    }
    source = projection.target_source.accuracy
    assert source is not None and source.status is AccuracyStatus.MEASURED
    assert source.samples is not None and source.samples > 6_000


def test_the_fake_series_spans_thirty_years_of_weekdays_and_repeats() -> None:
    series = fake_daily_series()

    assert 7_700 <= len(series) <= 7_900
    assert all(day.weekday() < 5 for day in series.dates)
    assert (series.last_date - series.dates[0]).days >= 30 * 365 - 7
    assert fake_daily_series().closes.tolist() == series.closes.tolist()


async def test_projecting_max_period_and_five_year_window_takes_under_one_second() -> None:
    timing = await time_projection(fake_daily_series(), MAX_PERIOD, LONGEST_WINDOW)
    record_timing("P1 projection, Max period, 5-year window, 10,000 paths", timing)

    assert [m.model for m in timing.projection.models] == list(ModelId)
    # Every model produced a value: technical scores but sets no targets past 3 months.
    with_targets = [m.model for m in timing.projection.models if m.targets is not None]
    assert with_targets == [ModelId.TREND_CHANNEL, ModelId.MONTE_CARLO, ModelId.RECORD_HIGH]
    technical = next(m for m in timing.projection.models if m.model is ModelId.TECHNICAL)
    assert technical.score is not None
    _assert_accuracy_of_every_model(timing.projection)
    assert timing.best_seconds < P1_BUDGET_SECONDS, timing.failure_message()


async def test_projecting_at_the_most_paths_the_settings_allow_takes_under_one_second() -> None:
    settings = ValuationSettings(
        parameters=ModelParameters(monte_carlo=MonteCarloParams(paths=MAX_PATHS))
    )

    timing = await time_projection(fake_daily_series(), MAX_PERIOD, LONGEST_WINDOW, settings)
    record_timing(f"P1 projection, Max period, 5-year window, {MAX_PATHS:,} paths", timing)

    assert MAX_PATHS == 50_000
    _assert_accuracy_of_every_model(timing.projection)
    assert timing.best_seconds < P1_BUDGET_SECONDS, timing.failure_message()


def _custom(start: date, end: date) -> AnalysisPeriod:
    return AnalysisPeriod.custom(DateRange(start, end))


# Periods whose trailing slices start on different days: the record high backtest cannot take
# its single expanding pass (milestone review 09 M1, F1 and F2).
SLIDING_CASES = [
    (AnalysisPeriod.of(PeriodPreset.TEN_YEARS), LONGEST_WINDOW, MAX_PATHS),
    (_custom(date(2001, 1, 1), date(2020, 12, 31)), LONGEST_WINDOW, MAX_PATHS),
    (_custom(date(1996, 6, 1), date(2025, 12, 31)), LONGEST_WINDOW, MAX_PATHS),
    (_custom(date(1996, 6, 1), date(2025, 12, 31)), SellWindow.weeks(1), 10_000),
]


@pytest.mark.parametrize(("period", "window", "paths"), SLIDING_CASES, ids=str)
async def test_projecting_a_sliding_trailing_period_takes_under_one_second(
    period: AnalysisPeriod, window: SellWindow, paths: int
) -> None:
    settings = ValuationSettings(
        parameters=ModelParameters(monte_carlo=MonteCarloParams(paths=paths))
    )

    timing = await time_projection(fake_daily_series(), period, window, settings)
    record_timing(f"P1 projection, {period}, {window} window, {paths:,} paths", timing)

    record_high = next(m for m in timing.projection.models if m.model is ModelId.RECORD_HIGH)
    assert record_high.accuracy is not None
    assert record_high.accuracy.status is AccuracyStatus.MEASURED
    source = timing.projection.target_source.accuracy
    assert source is not None and source.status is AccuracyStatus.MEASURED
    assert timing.best_seconds < P1_BUDGET_SECONDS, timing.failure_message()


def _near_flat(series: PriceSeries) -> PriceSeries:
    """The fake series' dates with closes of 100 wiggling by 1e-7: the trend channel's
    backtest once re-ran the live model on every such date (7.5 s)."""
    noise = np.random.default_rng(5).normal(0.0, 1e-7, len(series))
    return PriceSeries(series.dates, 100.0 * np.exp(noise))


async def test_projecting_a_near_flat_thirty_year_series_takes_under_one_second() -> None:
    timing = await time_projection(_near_flat(fake_daily_series()), MAX_PERIOD, LONGEST_WINDOW)
    record_timing("P1 projection, near-flat series, Max period, 5-year window", timing)

    _assert_accuracy_of_every_model(timing.projection)
    assert timing.best_seconds < P1_BUDGET_SECONDS, timing.failure_message()


async def test_a_failure_names_the_slowest_model() -> None:
    # A short series only supplies a projection; the timings are set by hand.
    timing = await time_projection(fake_daily_series(years=2), MAX_PERIOD, LONGEST_WINDOW)
    slow = replace(
        timing,
        best_seconds=1.4,
        model_seconds={
            ModelId.TREND_CHANNEL: 0.01,
            ModelId.MONTE_CARLO: 1.2,
            ModelId.RECORD_HIGH: 0.02,
            ModelId.TECHNICAL: 0.03,
        },
    )

    assert "1.400 s" in slow.failure_message()
    assert "slowest model: monte_carlo" in slow.failure_message()
