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

    async def history_stamp(self, symbol_ids: Sequence[SymbolId]) -> str | None:
        stamps = await self._marketdata.price_history_stamps(symbol_ids)
        if any(s not in stamps for s in symbol_ids):
            return None
        return ",".join(
            f"{s}:{st.first_day}:{st.last_day}:{st.count}"
            for s, st in sorted(stamps.items(), key=lambda item: str(item[0]))
        )
