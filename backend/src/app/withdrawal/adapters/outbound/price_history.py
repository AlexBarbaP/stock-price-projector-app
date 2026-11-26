"""`PriceHistoryReader` over `marketdata`'s published `MarketdataApi`: one batch query."""

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal

from app.marketdata.application.api import MarketdataApi
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.symbol_id import SymbolId

MAX_PERIOD = DateRange(date.min, date.max)


class MarketdataPriceHistory:
    def __init__(self, marketdata: MarketdataApi) -> None:
        self._marketdata = marketdata

    async def max_period_closes(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, Mapping[date, Decimal]]:
        batch = await self._marketdata.adjusted_close_series_batch(symbol_ids, MAX_PERIOD)
        return {s: {p.day: p.close for p in series.points} for s, series in batch.items()}
