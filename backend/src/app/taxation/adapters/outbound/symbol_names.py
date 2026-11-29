"""`SymbolNames` over marketdata's published interface: one batch symbol-summaries read."""

from collections.abc import Mapping, Sequence

from app.marketdata.application.api import MarketdataApi
from app.shared_kernel.symbol_id import SymbolId
from app.taxation.application.ports.outbound.symbol_names import SymbolLabel


class MarketdataSymbolNames:
    def __init__(self, marketdata: MarketdataApi) -> None:
        self._marketdata = marketdata

    async def labels(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, SymbolLabel]:
        summaries = await self._marketdata.symbol_summaries(symbol_ids)
        return {
            symbol_id: SymbolLabel(
                name=summary.name,
                ticker=summary.ticker,
                currency=summary.currency,
                isin=summary.isin,
            )
            for symbol_id, summary in summaries.items()
        }
