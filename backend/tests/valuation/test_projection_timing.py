"""P1: a live projection finishes in under 1 s on a 30-year series (spec 08, Grill Decision 21).

`ProjectSymbol` over the Max period and the longest sell window (5 years), all four models,
the default 10,000 Monte Carlo paths, with in-memory fakes for prices, settings and cache.
Specs 09 and 11 add their own timed calls through `tests.valuation.projection_timing`.
"""

from dataclasses import replace

from app.valuation.domain.model_result import ModelId
from app.valuation.domain.models.monte_carlo import MAX_PATHS, MonteCarloParams
from app.valuation.domain.valuation_settings import ModelParameters, ValuationSettings
from tests.valuation.projection_timing import (
    LONGEST_WINDOW,
    MAX_PERIOD,
    P1_BUDGET_SECONDS,
    fake_daily_series,
    record_timing,
    time_projection,
)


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
    assert timing.best_seconds < P1_BUDGET_SECONDS, timing.failure_message()


async def test_projecting_at_the_most_paths_the_settings_allow_takes_under_one_second() -> None:
    settings = ValuationSettings(
        parameters=ModelParameters(monte_carlo=MonteCarloParams(paths=MAX_PATHS))
    )

    timing = await time_projection(fake_daily_series(), MAX_PERIOD, LONGEST_WINDOW, settings)
    record_timing(f"P1 projection, Max period, 5-year window, {MAX_PATHS:,} paths", timing)

    assert MAX_PATHS == 50_000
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
