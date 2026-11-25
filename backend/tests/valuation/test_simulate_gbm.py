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
