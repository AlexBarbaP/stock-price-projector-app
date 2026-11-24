"""`SymbolCatalog` over marketdata's published interface."""

from collections.abc import Mapping, Sequence

from app.marketdata.application.api import MarketdataApi
from app.portfolio.application.ports.outbound.symbol_catalog import CatalogSymbol
from app.shared_kernel.symbol_id import SymbolId


class MarketdataSymbolCatalog:
    def __init__(self, marketdata: MarketdataApi) -> None:
        self._marketdata = marketdata

    async def summaries(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, CatalogSymbol]:
        summaries = await self._marketdata.symbol_summaries(symbol_ids)
        return {
            s: CatalogSymbol(symbol_id=s, isin=x.isin.value, ticker=x.ticker, name=x.name)
            for s, x in summaries.items()
        }
