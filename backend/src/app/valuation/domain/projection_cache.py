"""Cache key of one model's result: everything that model's result depends on (ADR 0044+).

Weights, thresholds and the target source are applied per request, so they are not in the key.
The key holds no settings version: a changed parameter changes the hash, so stale entries are
never read. The daily precompute prunes older last-price-date entries (`prune_older`); a result
version bump orphans the rest.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

from app.shared_kernel.symbol_id import SymbolId
from app.valuation.domain.model_result import ModelId
from app.valuation.domain.valuation_settings import ValuationSettings

RESULT_VERSION = 3
"""Bump when a model's maths or the payload shape changes; older entries then miss. Entries
with the accuracy result (spec 09) use this version."""

RESULT_VERSION_WITHOUT_ACCURACY = -RESULT_VERSION
"""Entries made without the accuracy check (their payload has no accuracy): the negated
version, so one bump moves both and neither ever answers the other's requests. Rows from
before spec 09 (version 2) are orphaned like any older version."""


def _model_parameters(settings: ValuationSettings, model: ModelId) -> dict[str, Any]:
    params = settings.parameters
    chosen = {
        ModelId.TREND_CHANNEL: params.trend_channel,
        ModelId.MONTE_CARLO: params.monte_carlo,
        ModelId.RECORD_HIGH: params.record_high,
        ModelId.TECHNICAL: params.technical,
    }[model]
    return {"params": asdict(chosen), "min_points": settings.min_points[model]}


def parameters_hash(settings: ValuationSettings, model: ModelId) -> str:
    """SHA-256 of the model's parameters and minimum data points as canonical JSON."""
    canonical = json.dumps(
        _model_parameters(settings, model), sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class ModelCacheKey:
    symbol_id: SymbolId
    model: ModelId
    period: str
    window: str
    parameters_hash: str
    last_price_date: date
    result_version: int = RESULT_VERSION
