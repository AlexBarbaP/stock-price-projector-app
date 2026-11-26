"""`SymbolCatalog` over marketdata's published interface."""

from collections.abc import Mapping, Sequence

from app.marketdata.application.api import MarketdataApi
from app.shared_kernel.symbol_id import SymbolId


class MarketdataSymbolCatalog:
    def __init__(self, marketdata: MarketdataApi) -> None:
        self._marketdata = marketdata

    async def added_symbol_ids(self) -> Sequence[SymbolId]:
        return await self._marketdata.added_symbol_ids()

    async def names(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, str]:
        summaries = await self._marketdata.symbol_summaries(symbol_ids)
        return {s: summary.name for s, summary in summaries.items()}
