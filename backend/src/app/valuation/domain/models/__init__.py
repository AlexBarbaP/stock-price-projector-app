"""Valuation models: one module per model, each exporting its params and `run`.

The registry maps every `ModelId` to a runner with the model's default parameters. Tickets
06 to 08 replace only their own module, never this file.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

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

DEFAULT_MIN_POINTS: Mapping[ModelId, int] = {
    ModelId.TREND_CHANNEL: 250,
    ModelId.MONTE_CARLO: 60,
    ModelId.RECORD_HIGH: 250,
    ModelId.TECHNICAL: 200,
}

REGISTRY: Mapping[ModelId, ModelRunner] = {
    ModelId.TREND_CHANNEL: lambda s, h, m, r: trend_channel.run(
        s, h, trend_channel.TrendChannelParams(), m, r
    ),
    ModelId.MONTE_CARLO: lambda s, h, m, r: monte_carlo.run(
        s, h, monte_carlo.MonteCarloParams(), m, r
    ),
    ModelId.RECORD_HIGH: lambda s, h, m, r: record_high.run(
        s, h, record_high.RecordHighParams(), m, r
    ),
    ModelId.TECHNICAL: lambda s, h, m, r: technical.run(s, h, technical.TechnicalParams(), m, r),
}
