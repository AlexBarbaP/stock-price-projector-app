"""`CloseOnDayReader` over `marketdata`'s published `MarketdataApi`: one batch query."""

from collections.abc import Mapping, Sequence
from datetime import date

from app.marketdata.application.api import MarketdataApi
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId


class MarketdataCloseOnDay:
    def __init__(self, marketdata: MarketdataApi) -> None:
        self._marketdata = marketdata

    async def closes_on(
        self, symbol_ids: Sequence[SymbolId], day: date
    ) -> Mapping[SymbolId, Money]:
        batch = await self._marketdata.adjusted_close_series_batch(symbol_ids, DateRange(day, day))
        return {
            s: Money(point.close, series.currency)
            for s, series in batch.items()
            for point in series.points
            if point.day == day
        }
