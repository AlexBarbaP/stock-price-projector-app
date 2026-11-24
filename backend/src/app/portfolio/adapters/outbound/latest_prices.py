"""`LatestPrices` over marketdata's published interface."""

from collections.abc import Mapping, Sequence

from app.marketdata.application.api import LatestPrice, MarketdataApi
from app.shared_kernel.symbol_id import SymbolId


class MarketdataLatestPrices:
    def __init__(self, marketdata: MarketdataApi) -> None:
        self._marketdata = marketdata

    async def latest(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, LatestPrice]:
        return await self._marketdata.latest_prices(symbol_ids)
