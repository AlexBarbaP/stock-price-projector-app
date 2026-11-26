"""Outbound port: cached model results, keyed on everything one model's result depends on.

Only model results are cached; data age, consensus and target source are computed per request.
"""

from collections.abc import Mapping, Sequence
from typing import Protocol

from app.valuation.domain.model_result import ModelId, ModelResult
from app.valuation.domain.projection_cache import ModelCacheKey


class ProjectionCache(Protocol):
    async def get_many(self, keys: Sequence[ModelCacheKey]) -> Mapping[ModelId, ModelResult]:
        """The hits among `keys`, by model, in one read."""
        ...

    async def put_many(self, entries: Mapping[ModelCacheKey, ModelResult]) -> None:
        """Store the misses in one write; an existing key keeps its payload."""
        ...
