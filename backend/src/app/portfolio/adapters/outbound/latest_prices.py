"""`LatestPrices` over marketdata's published interface."""

from collections.abc import Mapping, Sequence

from app.marketdata.application.api import MarketdataApi
from app.portfolio.application.ports.outbound.latest_prices import MarketPrice
from app.shared_kernel.symbol_id import SymbolId


class MarketdataLatestPrices:
    def __init__(self, marketdata: MarketdataApi) -> None:
        self._marketdata = marketdata

    async def latest(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, MarketPrice]:
        prices = await self._marketdata.latest_prices(symbol_ids)
        return {
            s: MarketPrice(price=p.price, as_of=p.as_of, data_age=p.data_age)
            for s, p in prices.items()
        }
