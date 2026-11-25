"""Technical indicators model: a stub until its own ticket replaces this file."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.valuation.domain.horizon import Horizon
from app.valuation.domain.model_result import ModelId, ModelResult
from app.valuation.domain.price_series import PriceSeries

MODEL = ModelId.TECHNICAL


@dataclass(frozen=True, slots=True)
class TechnicalParams:
    bollinger_length: int = 20
    bollinger_width: float = 2.0
    rsi_length: int = 14
    moving_average_length: int = 200


def run(
    series: PriceSeries,
    horizon: Horizon,
    params: TechnicalParams,
    min_points: int,
    rng: np.random.Generator,
) -> ModelResult:
    """No value yet."""
    del series, horizon, params, min_points, rng
    return ModelResult.no_value(MODEL, "not built yet")
