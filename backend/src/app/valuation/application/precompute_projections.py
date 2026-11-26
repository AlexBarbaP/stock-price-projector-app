"""PrecomputeProjections: fill the projection cache for the sell-window presets (spec 12).

For each Symbol and each preset window of `SELL_WINDOW_PRESETS`, the projection at the period
the settings suggest, all models with accuracy, is computed from the series already loaded and
written under the key a live projection reads. Entries with an older last price date are then
deleted for the Symbols that succeeded.

The cache is written in one batch at the end and never read here (a Symbol's entries for its
latest price date and the current parameters are what is being made), so a batch of Symbols
costs one write however many projections it holds. The model work of each projection runs in
the compute executor, so requests are served while it computes.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from app.ports.compute import ComputeExecutor
from app.shared_kernel.clock import Clock
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.ports.outbound.price_series_source import (
    PriceSeriesSource,
    SymbolSeries,
)
from app.valuation.application.ports.outbound.projection_cache import (
    PrunableProjectionCache,
)
from app.valuation.application.ports.outbound.valuation_settings_repository import (
    ValuationSettingsReader,
)
from app.valuation.application.project_symbol import ProjectSymbol
from app.valuation.domain.model_result import ModelId, ModelResult
from app.valuation.domain.projection_cache import ModelCacheKey
from app.valuation.domain.sell_window import SellWindow
from app.valuation.domain.valuation_settings import ValuationSettings


@dataclass(frozen=True, slots=True)
class PrecomputeFailure:
    symbol_id: SymbolId
    error: Exception


@dataclass(frozen=True, slots=True)
class PrecomputeResult:
    """What a precompute did: the Symbols that failed, the cache entries put (an entry already
    cached is kept as it is) and the older entries pruned."""

    failures: list[PrecomputeFailure]
    written: int
    pruned: int


class _WriteBuffer:
    """A `ProjectionCache` that never hits and collects what is put, for one flush."""

    def __init__(self) -> None:
        self.entries: dict[ModelCacheKey, ModelResult] = {}

    async def get_many(self, keys: Sequence[ModelCacheKey]) -> Mapping[ModelId, ModelResult]:
        return {}

    async def put_many(self, entries: Mapping[ModelCacheKey, ModelResult]) -> int:
        self.entries.update(entries)
        return len(entries)


class PrecomputeProjections:
    def __init__(
        self,
        prices: PriceSeriesSource,
        settings: ValuationSettingsReader,
        cache: PrunableProjectionCache,
        clock: Clock,
        windows: Sequence[SellWindow],
        compute: ComputeExecutor,
    ) -> None:
        self._buffer = _WriteBuffer()
        self._projector = ProjectSymbol(prices, settings, self._buffer, clock, compute)
        self._cache = cache
        self._windows = windows

    async def __call__(
        self, held: Mapping[SymbolId, SymbolSeries], settings: ValuationSettings
    ) -> PrecomputeResult:
        """Precompute every Symbol in `held`; a Symbol whose projection raises is skipped (its
        old entries stay) and reported in the result."""
        failures: list[PrecomputeFailure] = []
        done: dict[SymbolId, date] = {}
        for symbol_id, series in held.items():
            try:
                await self._symbol(symbol_id, series, settings)
            except Exception as error:
                failures.append(PrecomputeFailure(symbol_id, error))
                self._drop(symbol_id)
            else:
                done[symbol_id] = series.series.last_date
        written = await self._cache.put_many(self._buffer.entries)
        pruned = await self._cache.prune_older(done)
        self._buffer.entries.clear()
        return PrecomputeResult(failures, written, pruned)

    async def _symbol(
        self, symbol_id: SymbolId, series: SymbolSeries, settings: ValuationSettings
    ) -> None:
        for window in self._windows:
            await self._projector.project_loaded(symbol_id, series, settings, None, window)

    def _drop(self, symbol_id: SymbolId) -> None:
        for key in [k for k in self._buffer.entries if k.symbol_id == symbol_id]:
            del self._buffer.entries[key]
