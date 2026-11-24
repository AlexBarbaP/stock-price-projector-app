"""Query: one Symbol by ID."""

from app.marketdata.application.errors import SymbolNotFoundError
from app.marketdata.application.ports.outbound.symbol_reader import SymbolReader
from app.marketdata.application.queries.views import SymbolView
from app.shared_kernel.symbol_id import SymbolId


class GetSymbol:
    def __init__(self, reader: SymbolReader) -> None:
        self._reader = reader

    async def __call__(self, symbol_id: SymbolId) -> SymbolView:
        view = await self._reader.get(symbol_id)
        if view is None:
            raise SymbolNotFoundError
        return view
