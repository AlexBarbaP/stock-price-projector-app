"""Query: one Symbol by ID."""

from app.marketdata.application.errors import SymbolNotFoundError
from app.marketdata.application.ports.outbound.symbol_reader import SymbolReader
from app.marketdata.application.queries.latest_prices import GetLatestPrices
from app.marketdata.application.queries.views import SymbolView, latest_price_view
from app.shared_kernel.symbol_id import SymbolId


class GetSymbol:
    def __init__(self, reader: SymbolReader, latest: GetLatestPrices) -> None:
        self._reader = reader
        self._latest = latest

    async def __call__(self, symbol_id: SymbolId) -> SymbolView:
        view = await self._reader.get(symbol_id)
        if view is None:
            raise SymbolNotFoundError
        latest = (await self._latest([symbol_id])).get(symbol_id)
        return view.model_copy(update={"latest_price": latest_price_view(latest)})
