"""`PriceSeriesSource` over marketdata's published interface."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date

from app.marketdata.application.api import MarketdataApi
from app.marketdata.application.api import PriceSeries as StoredSeries
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.errors import NoPricesError, SymbolNotFoundError
from app.valuation.application.ports.outbound.price_series_source import SymbolSeries
from app.valuation.domain.price_series import PriceSeries

EVERYTHING = DateRange(date.min, date.max)


def _held(stored: StoredSeries) -> SymbolSeries:
    points = stored.points
    series = PriceSeries.of([p.day for p in points], [float(p.close) for p in points])
    return SymbolSeries(series, stored.currency, tuple(p.close for p in points))


class MarketdataPriceSeries:
    """One price query per call: the whole stored history, Decimal rows to floats (the one
    Decimal -> float point on the way in)."""

    def __init__(self, marketdata: MarketdataApi) -> None:
        self._marketdata = marketdata

    async def full_series(self, symbol_id: SymbolId) -> SymbolSeries:
        if symbol_id not in await self._marketdata.symbol_summaries([symbol_id]):
            raise SymbolNotFoundError
        stored = await self._marketdata.adjusted_close_series(symbol_id, EVERYTHING)
        if not stored.points:
            raise NoPricesError
        return _held(stored)

    async def full_series_batch(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, SymbolSeries]:
        batch = await self._marketdata.adjusted_close_series_batch(symbol_ids, EVERYTHING)
        return {symbol_id: _held(s) for symbol_id, s in batch.items() if s.points}
