"""Monte Carlo historical targets: exact terminal draws per evaluation date (spec 09, GD2)."""

import math
from datetime import date, timedelta
from uuid import UUID

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.shared_kernel.symbol_id import SymbolId
from app.valuation.domain.accuracy import HistoricalTargets, evaluation_plan
from app.valuation.domain.analysis_period import AnalysisPeriod, PeriodPreset
from app.valuation.domain.gbm import estimate_gbm
from app.valuation.domain.historical_targets.monte_carlo import (
    historical_targets_monte_carlo,
    trailing_gbm,
)
from app.valuation.domain.horizon import weekdays_after
from app.valuation.domain.models.monte_carlo import HARD_FLOOR, MonteCarloParams
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.seed import derive_seed
from app.valuation.domain.sell_window import SellWindow

MAX = AnalysisPeriod.of(PeriodPreset.MAX)
ONE_MONTH = SellWindow.months(1)
PARAMS = MonteCarloParams()


def _rng(seed: int = 7) -> np.random.Generator:
    return np.random.Generator(np.random.PCG64(seed))


def _weekdays(start: date, count: int) -> list[date]:
    days: list[date] = []
    day = start
    while len(days) < count:
        if day.weekday() < 5:
            days.append(day)
        day += timedelta(days=1)
    return days


def _targets(
    series: PriceSeries, window: SellWindow = ONE_MONTH, seed: int = 7
) -> HistoricalTargets:
    plan = evaluation_plan(series, MAX, window, HARD_FLOOR)
    result = historical_targets_monte_carlo(series, plan, window, PARAMS, _rng(seed))
    assert isinstance(result, HistoricalTargets)
    return result


def test_zero_volatility_puts_every_target_on_the_drifted_close() -> None:
    days = _weekdays(date(2024, 1, 1), 120)
    series = PriceSeries.of(days, [100.0 * np.exp(0.001 * i) for i in range(120)])
    plan = evaluation_plan(series, MAX, ONE_MONTH, HARD_FLOOR)

    targets = _targets(series)

    assert len(targets) == len(plan) > 0
    for j, index in enumerate(int(i) for i in plan.indices):
        day = days[index]
        steps = weekdays_after(day, ONE_MONTH.end_date(day))
        expected = 100.0 * np.exp(0.001 * index) * np.exp(0.001 * steps)
        assert targets.low[j] == np.float64(targets.fair[j]) == targets.high[j]
        assert abs(targets.fair[j] / expected - 1) < 1e-9
    assert targets.score is None


def _gbm_series(count: int = 600, seed: int = 3) -> PriceSeries:
    rng = np.random.default_rng(seed)
    log_returns = rng.normal(0.0004, 0.012, count - 1)
    closes = 80.0 * np.exp(np.concatenate(([0.0], np.cumsum(log_returns))))
    return PriceSeries.of(_weekdays(date(2023, 1, 2), count), closes)


# Standard errors of sample quantiles of N(0, 1) over 1,000 draws: sqrt(p(1-p)/N) / pdf(z_p).
_SE_MEDIAN = math.sqrt(0.25 / 1000) / (1 / math.sqrt(2 * math.pi))
_Z90 = 1.2815515655446004
_SE_TAIL = math.sqrt(0.09 / 1000) / (math.exp(-_Z90 * _Z90 / 2) / math.sqrt(2 * math.pi))
# 72 checks (24 dates x 3 targets): at 3 standard errors about one stream in five fails one by
# chance (the order-statistic draws of ticket 09-04 hit 3.26 on one median); at 4, about 1 in 200.
_BOUND = 4


def test_targets_follow_the_analytic_log_normal_of_each_dates_trailing_returns() -> None:
    series = _gbm_series()
    plan = evaluation_plan(series, MAX, ONE_MONTH, HARD_FLOOR)
    targets = _targets(series)

    for j in range(0, len(plan), 25):
        index = int(plan.indices[j])
        trailing = series.closes[int(plan.trailing_start_index[j]) : index + 1]
        estimate = estimate_gbm(trailing)
        day = series.dates[index]
        steps = weekdays_after(day, ONE_MONTH.end_date(day))
        centre = math.log(series.closes[index]) + estimate.drift * steps
        spread = estimate.volatility * math.sqrt(steps)
        expected = {
            "low": (targets.low[j], centre - _Z90 * spread, _SE_TAIL),
            "fair": (targets.fair[j], centre, _SE_MEDIAN),
            "high": (targets.high[j], centre + _Z90 * spread, _SE_TAIL),
        }
        for name, (got, log_expected, se) in expected.items():
            assert abs(math.log(got) - log_expected) <= _BOUND * se * spread, (name, j)


def test_the_same_inputs_give_identical_arrays() -> None:
    series = _gbm_series()

    first, second = _targets(series), _targets(series)

    for a, b in ((first.low, second.low), (first.fair, second.fair), (first.high, second.high)):
        assert np.array_equal(a, b)


def test_a_different_last_price_date_seeds_different_draws() -> None:
    series = _gbm_series()
    symbol = SymbolId(UUID("00000000-0000-4000-8000-000000000903"))
    seeds = [
        derive_seed(symbol, MAX, ONE_MONTH, last, salt="backtest")
        for last in (date(2025, 4, 1), date(2025, 4, 2))
    ]

    first, second = (_targets(series, seed=seed) for seed in seeds)

    assert not np.array_equal(first.fair, second.fair)


@settings(max_examples=25, deadline=None)
@given(
    cut=st.integers(min_value=0, max_value=10_000),
    later=st.lists(
        st.floats(min_value=1.0, max_value=1000.0, allow_nan=False), min_size=1, max_size=40
    ),
)
def test_a_dates_targets_use_no_close_after_it(cut: int, later: list[float]) -> None:
    series = _gbm_series(count=120)
    plan = evaluation_plan(series, MAX, ONE_MONTH, HARD_FLOOR)
    kept = cut % len(plan) + 1
    last = int(plan.indices[kept - 1])
    changed_closes = series.closes.copy()
    tail = changed_closes[last + 1 :]
    tail[:] = np.resize(np.array(later), len(tail))
    changed = PriceSeries.of(series.dates, changed_closes)

    before = historical_targets_monte_carlo(series, plan, ONE_MONTH, PARAMS, _rng())
    after = historical_targets_monte_carlo(changed, plan, ONE_MONTH, PARAMS, _rng())

    for a, b in ((before.low, after.low), (before.fair, after.fair), (before.high, after.high)):
        assert np.array_equal(a[:kept], b[:kept])


@pytest.mark.parametrize("period", [MAX, AnalysisPeriod.of(PeriodPreset.ONE_YEAR)], ids=str)
def test_each_dates_drift_and_volatility_equal_estimate_gbm_on_its_trailing_slice(
    period: AnalysisPeriod,
) -> None:
    series = _gbm_series()
    plan = evaluation_plan(series, period, ONE_MONTH, HARD_FLOOR)

    drift, volatility = trailing_gbm(series, plan)

    for j, index in enumerate(int(i) for i in plan.indices):
        estimate = estimate_gbm(series.closes[int(plan.trailing_start_index[j]) : index + 1])
        assert abs(drift[j] - estimate.drift) <= 1e-12
        assert abs(volatility[j] - estimate.volatility) <= 1e-12
