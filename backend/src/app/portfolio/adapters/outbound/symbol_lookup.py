"""`SymbolLookup` over marketdata's published interface."""

from collections.abc import Mapping, Sequence

from app.marketdata.application.api import MarketdataApi, SymbolSummary
from app.portfolio.domain.product_matching import Candidate
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId


def _candidate(s: SymbolSummary) -> Candidate:
    return Candidate(s.symbol_id, s.isin.value, s.exchange, s.ticker, s.name, s.currency)


class MarketdataSymbolLookup:
    def __init__(self, marketdata: MarketdataApi) -> None:
        self._marketdata = marketdata

    async def find_by_isins(self, isins: Sequence[str]) -> Mapping[str, Sequence[Candidate]]:
        valid: list[ISIN] = []
        for text in dict.fromkeys(isins):
            try:
                valid.append(ISIN(text))
            except InvalidValueError:
                continue  # a malformed ISIN matches no Symbol
        if not valid:
            return {}
        found = await self._marketdata.find_symbols_by_isins(valid)
        return {isin.value: [_candidate(s) for s in symbols] for isin, symbols in found.items()}

    async def get(self, symbol_id: SymbolId) -> Candidate | None:
        found = await self._marketdata.symbol_summaries([symbol_id])
        summary = found.get(symbol_id)
        return None if summary is None else _candidate(summary)
