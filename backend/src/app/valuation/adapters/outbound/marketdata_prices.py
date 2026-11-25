"""`PriceSeriesSource` over marketdata's published interface."""

from __future__ import annotations

from datetime import date

from app.marketdata.application.api import MarketdataApi
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.errors import NoPricesError, SymbolNotFoundError
from app.valuation.domain.price_series import PriceSeries

EVERYTHING = DateRange(date.min, date.max)


class MarketdataPriceSeries:
    """One price query per call: the whole stored history, Decimal rows to floats (the one
    Decimal -> float point on the way in)."""

    def __init__(self, marketdata: MarketdataApi) -> None:
        self._marketdata = marketdata

    async def full_series(self, symbol_id: SymbolId) -> PriceSeries:
        if symbol_id not in await self._marketdata.symbol_summaries([symbol_id]):
            raise SymbolNotFoundError
        points = (await self._marketdata.adjusted_close_series(symbol_id, EVERYTHING)).points
        if not points:
            raise NoPricesError
        return PriceSeries.of([p.day for p in points], [float(p.close) for p in points])
