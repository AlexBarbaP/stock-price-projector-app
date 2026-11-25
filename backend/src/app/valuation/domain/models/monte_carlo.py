"""Monte Carlo (GBM): seeded price paths from today's close to the window's end.

Daily drift and volatility come from the period's log returns. Every path takes one step per
weekday of the horizon, starting at today's price (the horizon's last close). Low / fair / high
are the 10th / 50th / 90th percentiles of the terminal price; the touch probability is the share
of paths whose highest price after any step reaches the high. The model gives no score (spec 08,
Grill Decision 13).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.gbm import estimate_gbm, simulate_gbm_paths
from app.valuation.domain.horizon import Horizon
from app.valuation.domain.model_result import ModelId, ModelResult, ModelWarning
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.valuation import TargetPrices

MODEL = ModelId.MONTE_CARLO
HARD_FLOOR = 3
MAX_PATHS = 100_000
PERCENTILES = (10.0, 50.0, 90.0)


@dataclass(frozen=True, slots=True)
class MonteCarloParams:
    """`paths`: number of simulated paths, 1 to 100,000."""

    paths: int = 10_000

    def __post_init__(self) -> None:
        if not 1 <= self.paths <= MAX_PATHS:
            raise InvalidValueError(f"Monte Carlo paths must be 1..{MAX_PATHS}, got {self.paths}")


def run(
    series: PriceSeries,
    horizon: Horizon,
    params: MonteCarloParams,
    min_points: int,
    rng: np.random.Generator,
) -> ModelResult:
    """Percentile targets and touch probability; never a score."""
    have = len(series)
    warnings = (
        (ModelWarning.too_few_data(MODEL, have=have, need=min_points),) if have < min_points else ()
    )
    if have < HARD_FLOOR:
        reason = f"Monte Carlo needs at least {HARD_FLOOR} closes; the period holds {have}."
        return ModelResult.no_value(MODEL, reason, warnings=warnings)
    estimate = estimate_gbm(series.closes)
    paths = simulate_gbm_paths(
        horizon.last_close,
        estimate.drift,
        estimate.volatility,
        max(horizon.steps, 1),
        params.paths,
        rng,
    )
    low, fair, high = (float(v) for v in np.percentile(paths.terminal, PERCENTILES))
    if not all(math.isfinite(v) and v > 0 for v in (low, fair, high)):
        reason = "The simulated prices run out of range by the end of the sell window."
        return ModelResult.no_value(MODEL, reason, warnings=warnings)
    return ModelResult(
        MODEL,
        TargetPrices(low=low, fair=fair, high=high),
        warnings=warnings,
        touch_probability=float(np.mean(paths.maximum >= high)),
    )
