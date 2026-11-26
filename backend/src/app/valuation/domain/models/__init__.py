"""Valuation models: one module per model, each exporting its params, constants and `run`.

This file gathers the per-model constants into the tables the settings need and names the
shape of a bound runner. The application binds the stored parameters to each `run`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from types import MappingProxyType

import numpy as np

from app.valuation.domain.horizon import Horizon
from app.valuation.domain.model_result import ModelId, ModelResult
from app.valuation.domain.models import monte_carlo, record_high, technical, trend_channel
from app.valuation.domain.price_series import PriceSeries

type ModelRunner = Callable[[PriceSeries, Horizon, int, np.random.Generator], ModelResult]
"""`(series, horizon, min_points, rng) -> ModelResult`, parameters bound.

`series` is the analysis period's closes, the data a model learns from. Today's price is
`horizon.last_close` (on `horizon.last_date`), never `series.last_close`: a custom period may
end before the last price date.
"""

DEFAULT_MIN_POINTS: Mapping[ModelId, int] = MappingProxyType(
    {
        ModelId.TREND_CHANNEL: trend_channel.DEFAULT_MIN_POINTS,
        ModelId.MONTE_CARLO: monte_carlo.DEFAULT_MIN_POINTS,
        ModelId.RECORD_HIGH: record_high.DEFAULT_MIN_POINTS,
        ModelId.TECHNICAL: technical.DEFAULT_MIN_POINTS,
    }
)

HARD_FLOORS: Mapping[ModelId, int] = MappingProxyType(
    {
        ModelId.TREND_CHANNEL: trend_channel.HARD_FLOOR,
        ModelId.MONTE_CARLO: monte_carlo.HARD_FLOOR,
        ModelId.RECORD_HIGH: record_high.HARD_FLOOR,
    }
)
"""Closes below which a model gives no value; the technical floor follows its lengths."""
