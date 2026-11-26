"""Outbound port: cached model results, keyed on everything one model's result depends on.

Only model results are cached; data age, consensus and target source are computed per request.
"""

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Protocol

from app.shared_kernel.symbol_id import SymbolId
from app.valuation.domain.model_result import ModelId, ModelResult
from app.valuation.domain.projection_cache import ModelCacheKey


class ProjectionCache(Protocol):
    async def get_many(self, keys: Sequence[ModelCacheKey]) -> Mapping[ModelId, ModelResult]:
        """The hits among `keys`, by model, in one read."""
        ...

    async def put_many(self, entries: Mapping[ModelCacheKey, ModelResult]) -> int:
        """Store the misses in one write; an existing key keeps its payload. The number of
        entries inserted."""
        ...


class PrunableProjectionCache(ProjectionCache, Protocol):
    """The cache the daily precompute fills: it also evicts."""

    async def prune_older(self, latest: Mapping[SymbolId, date]) -> int:
        """Delete each Symbol's entries whose last price date is before its date in `latest`,
        in one statement; other Symbols' entries stay. The number of entries deleted."""
        ...
