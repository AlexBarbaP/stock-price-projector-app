"""`SymbolCatalog` over marketdata's published interface."""

from collections.abc import Mapping, Sequence

from app.marketdata.application.api import MarketdataApi, SymbolSummary
from app.shared_kernel.symbol_id import SymbolId


class MarketdataSymbolCatalog:
    def __init__(self, marketdata: MarketdataApi) -> None:
        self._marketdata = marketdata

    async def summaries(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, SymbolSummary]:
        return await self._marketdata.symbol_summaries(symbol_ids)
