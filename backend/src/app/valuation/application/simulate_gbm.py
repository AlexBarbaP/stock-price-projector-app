"""Published GBM simulation: monthly paths with a withdrawal, for spec 11's longevity projection.

Drift and volatility come from an arbitrary daily value series (spec 11 passes the
holdings-weighted portfolio series) through the same estimator and path primitive as the Monte
Carlo model. The seed becomes the generator here (PCG64 via `default_rng`); the domain never
seeds one.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal

import numpy as np

from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.rounding import from_model_float
from app.valuation.domain.gbm import estimate_gbm, simulate_gbm_paths

TRADING_DAYS_PER_YEAR = 252
MONTHS_PER_YEAR = 12
MIN_VALUES = 3
MAX_PATHS = 100_000
MAX_HORIZON_MONTHS = 1_200
_RATE_QUANTUM = Decimal("0.000001")


@dataclass(frozen=True, slots=True)
class GbmSimulationRequest:
    """`daily_values` oldest first (3 or more, all > 0); paths 1..100,000; 1..1,200 months."""

    daily_values: Sequence[Decimal]
    start_value: Decimal
    monthly_withdrawal: Decimal
    paths: int
    horizon_months: int
    seed: int

    def __post_init__(self) -> None:
        if len(self.daily_values) < MIN_VALUES:
            raise InvalidValueError(f"a GBM simulation needs {MIN_VALUES} or more daily values")
        if not all(v.is_finite() and v > 0 for v in self.daily_values):
            raise InvalidValueError("daily values must be finite and > 0")
        if not (self.start_value.is_finite() and self.start_value > 0):
            raise InvalidValueError("the start value must be > 0")
        if not (self.monthly_withdrawal.is_finite() and self.monthly_withdrawal >= 0):
            raise InvalidValueError("the monthly withdrawal must be >= 0")
        if not 1 <= self.paths <= MAX_PATHS:
            raise InvalidValueError(f"paths must be 1..{MAX_PATHS}, got {self.paths}")
        if not 1 <= self.horizon_months <= MAX_HORIZON_MONTHS:
            raise InvalidValueError(f"the horizon must be 1..{MAX_HORIZON_MONTHS} months")
        if self.seed < 0:
            raise InvalidValueError("the seed must be >= 0")


@dataclass(frozen=True, slots=True)
class GbmSimulationResult:
    """Annual drift and volatility (6 dp) and, per path, the months paid in full."""

    drift_annual: Decimal
    volatility_annual: Decimal
    months_paid: tuple[int, ...]


def _rate(value: float) -> Decimal:
    return from_model_float(value).quantize(_RATE_QUANTUM, rounding=ROUND_HALF_EVEN)


def simulate_gbm(request: GbmSimulationRequest) -> GbmSimulationResult:
    """Monthly GBM paths from `start_value`, the withdrawal taken after each month's growth."""
    values = np.array([float(v) for v in request.daily_values], dtype=np.float64)
    estimate = estimate_gbm(values)
    drift_annual = estimate.drift * TRADING_DAYS_PER_YEAR
    volatility_annual = estimate.volatility * math.sqrt(TRADING_DAYS_PER_YEAR)
    paths = simulate_gbm_paths(
        float(request.start_value),
        drift_annual / MONTHS_PER_YEAR,
        volatility_annual / math.sqrt(MONTHS_PER_YEAR),
        request.horizon_months,
        request.paths,
        np.random.default_rng(request.seed),
        withdrawals=float(request.monthly_withdrawal),
    )
    return GbmSimulationResult(
        drift_annual=_rate(drift_annual),
        volatility_annual=_rate(volatility_annual),
        months_paid=tuple(int(m) for m in paths.steps_paid),
    )
