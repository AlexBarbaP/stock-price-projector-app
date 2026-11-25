"""`ClosePrices` over marketdata's published interface: one batch close-series read."""

from collections.abc import Mapping, Sequence

from app.marketdata.application.api import MarketdataApi
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.symbol_id import SymbolId
from app.taxation.domain.box3_estimate import DatedClose


class MarketdataClosePrices:
    def __init__(self, marketdata: MarketdataApi) -> None:
        self._marketdata = marketdata

    async def series(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, Sequence[DatedClose]]:
        batch = await self._marketdata.adjusted_close_series_batch(symbol_ids, period)
        return {
            s: [DatedClose(p.day, p.close) for p in series.points] for s, series in batch.items()
        }
