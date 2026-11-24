"""Query: search the provider for listings and mark which can be added."""

from app.marketdata.application.ports.outbound.market_data_provider import MarketDataProvider
from app.marketdata.application.ports.outbound.symbol_reader import SymbolReader
from app.marketdata.application.queries.views import ListingView
from app.shared_kernel.currency import Currency

MAX_RESULTS = 20
NON_EUR_REASON = "Only EUR listings can be added"
ALREADY_ADDED_REASON = "Already added"
_EUR = Currency("EUR")


class SearchSymbols:
    def __init__(self, provider: MarketDataProvider, reader: SymbolReader) -> None:
        self._provider = provider
        self._reader = reader

    async def __call__(self, query: str) -> list[ListingView]:
        """Raises `ProviderError` or `ProviderUnavailableError`: search has no stored fallback."""
        listings = (await self._provider.search(query))[:MAX_RESULTS]
        tracked = await self._reader.symbol_ids_of_listings(
            [(item.isin, item.exchange, item.ticker) for item in listings]
        )
        results: list[ListingView] = []
        for item in listings:
            symbol_id = tracked.get((item.isin, item.exchange, item.ticker))
            if symbol_id is not None:
                can_add, reason = False, ALREADY_ADDED_REASON
            elif item.currency != _EUR:
                can_add, reason = False, NON_EUR_REASON
            else:
                can_add, reason = True, None
            results.append(
                ListingView(
                    isin=item.isin.value,
                    exchange=item.exchange,
                    ticker=item.ticker,
                    name=item.name,
                    currency=item.currency.code,
                    can_add=can_add,
                    reason=reason,
                    symbol_id=None if symbol_id is None else symbol_id.value,
                )
            )
        return results
