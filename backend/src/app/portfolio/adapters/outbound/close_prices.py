"""`ClosePrices` over marketdata's published interface: one batch close-series read."""

from collections.abc import Mapping, Sequence

from app.marketdata.application.api import MarketdataApi
from app.portfolio.application.ports.outbound.close_prices import DailyClose
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.symbol_id import SymbolId


class MarketdataClosePrices:
    def __init__(self, marketdata: MarketdataApi) -> None:
        self._marketdata = marketdata

    async def series(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, Sequence[DailyClose]]:
        batch = await self._marketdata.adjusted_close_series_batch(symbol_ids, period)
        return {
            s: [DailyClose(p.day, p.close) for p in series.points] for s, series in batch.items()
        }
