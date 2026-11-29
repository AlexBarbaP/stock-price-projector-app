"""Published GBM simulation for spec 11's longevity (plan 08, "Contracts with other specs")."""

import math
from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest

from app.shared_kernel.errors import InvalidValueError
from app.valuation.application.api import GbmSimulationRequest, GbmSimulationResult
from app.valuation.application.simulate_gbm import simulate_gbm
from app.valuation.domain.gbm import estimate_gbm
from app.valuation.domain.horizon import Horizon
from app.valuation.domain.models.monte_carlo import MonteCarloParams, run
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.sell_window import SellWindow

FLAT = [Decimal(250)] * 30
MONTHS_PAID_SEED_5 = (240, 18, 240, 240, 76)
"""Recorded before the yearly values existed: the stream must not move."""


def _request(
    daily_values: list[Decimal] = FLAT,
    *,
    withdrawal: str = "10000",
    paths: int = 100,
    months: int = 12,
    seed: int = 1,
) -> GbmSimulationRequest:
    return GbmSimulationRequest(
        daily_values=daily_values,
        start_value=Decimal(100_000),
        monthly_withdrawal=Decimal(withdrawal),
        paths=paths,
        horizon_months=months,
        seed=seed,
    )


@pytest.mark.parametrize(
    ("withdrawal", "months_paid"),
    [("10000", 10), ("9000", 11), ("0", 12)],
)
def test_a_flat_series_pays_until_the_start_value_runs_out(
    withdrawal: str, months_paid: int
) -> None:
    result = simulate_gbm(_request(withdrawal=withdrawal))

    assert result.drift_annual == Decimal("0.000000")
    assert result.volatility_annual == Decimal("0.000000")
    assert result.months_paid == (months_paid,) * 100


def _exponential() -> list[float]:
    return [100 * math.exp(0.001 * i) for i in range(100)]


def test_annual_drift_and_volatility_come_from_the_daily_log_returns() -> None:
    result = simulate_gbm(_request([Decimal(repr(v)) for v in _exponential()]))

    assert result.drift_annual == Decimal("0.252000")
    assert result.volatility_annual == Decimal("0.000000")


def test_the_estimates_are_the_ones_the_monte_carlo_model_steps_with() -> None:
    values = _exponential()
    result = simulate_gbm(_request([Decimal(repr(v)) for v in values]))
    estimate = estimate_gbm(np.array(values))
    dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(len(values))]
    series = PriceSeries.of(dates, values)
    horizon = Horizon.of(SellWindow.weeks(1), series.last_date, series.last_close)

    model = run(series, horizon, MonteCarloParams(paths=10), 3, np.random.default_rng(0))

    assert round(Decimal(estimate.drift * 252), 6) == result.drift_annual
    assert estimate.volatility == 0
    assert model.targets is not None
    assert model.targets.fair == pytest.approx(values[-1] * math.exp(0.001 * horizon.steps))


def test_months_paid_repeat_for_a_seed_with_one_entry_per_path() -> None:
    volatile = [Decimal(100 + 7 * (i % 5) - 3 * (i % 3)) for i in range(250)]

    first = simulate_gbm(_request(volatile, withdrawal="900", paths=300, months=240, seed=5))
    again = simulate_gbm(_request(volatile, withdrawal="900", paths=300, months=240, seed=5))
    other = simulate_gbm(_request(volatile, withdrawal="900", paths=300, months=240, seed=6))

    assert isinstance(first, GbmSimulationResult)
    assert len(first.months_paid) == 300
    assert all(0 <= m <= 240 for m in first.months_paid)
    assert first == again
    assert other.months_paid != first.months_paid


def test_a_flat_series_gives_the_value_after_each_full_year_of_withdrawals() -> None:
    result = simulate_gbm(_request(withdrawal="3000", paths=5, months=36))

    # 100,000 less 12 x 3,000 a year; the 34th month falls short (1,000 left), so 0 after it.
    assert [(y.years, y.p10, y.p50, y.p90) for y in result.yearly_values] == [
        (0, Decimal(100_000), Decimal(100_000), Decimal(100_000)),
        (1, Decimal(64_000), Decimal(64_000), Decimal(64_000)),
        (2, Decimal(28_000), Decimal(28_000), Decimal(28_000)),
        (3, Decimal(0), Decimal(0), Decimal(0)),
    ]


def test_yearly_values_cover_full_years_only_and_are_ordered_by_percentile() -> None:
    volatile = [Decimal(100 + 7 * (i % 5) - 3 * (i % 3)) for i in range(250)]

    result = simulate_gbm(_request(volatile, withdrawal="900", paths=300, months=30, seed=5))

    assert [y.years for y in result.yearly_values] == [0, 1, 2]
    later = result.yearly_values[1:]
    assert all(y.p10 < y.p50 < y.p90 for y in later)


def test_yearly_values_leave_the_months_paid_unchanged() -> None:
    """Recording the yearly values draws nothing from the generator."""
    volatile = [Decimal(100 + 7 * (i % 5) - 3 * (i % 3)) for i in range(250)]
    request = _request(volatile, withdrawal="900", paths=300, months=240, seed=5)

    assert simulate_gbm(request).months_paid[:5] == MONTHS_PAID_SEED_5


@pytest.mark.parametrize(
    "changes",
    [
        {"daily_values": [Decimal(1), Decimal(2)]},
        {"daily_values": [Decimal(1), Decimal(0), Decimal(2)]},
        {"daily_values": [Decimal(1), Decimal("NaN"), Decimal(2)]},
        {"paths": 0},
        {"paths": 100_001},
        {"horizon_months": 0},
        {"horizon_months": 1_201},
        {"start_value": Decimal(0)},
        {"monthly_withdrawal": Decimal(-1)},
        {"seed": -1},
    ],
)
def test_invalid_input_is_rejected(changes: dict[str, object]) -> None:
    fields: dict[str, object] = {
        "daily_values": FLAT,
        "start_value": Decimal(100_000),
        "monthly_withdrawal": Decimal(1000),
        "paths": 10,
        "horizon_months": 12,
        "seed": 0,
    } | changes

    with pytest.raises(InvalidValueError):
        GbmSimulationRequest(**fields)  # pyright: ignore[reportArgumentType] - bad input on purpose
