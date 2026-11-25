"""Query: the provider's listings of one ISIN, for other modules (published interface)."""

from app.marketdata.application.api import ListingSummary, ListingsUnavailableError
from app.marketdata.application.errors import ProviderError
from app.marketdata.application.ports.outbound.market_data_provider import MarketDataProvider
from app.shared_kernel.isin import ISIN


class ListingsOfIsin:
    def __init__(self, provider: MarketDataProvider | None) -> None:
        self._provider = provider

    async def __call__(self, isin: ISIN) -> list[ListingSummary]:
        """One provider search by ISIN; listings of another ISIN are dropped. Raises
        `ListingsUnavailableError` when no provider is configured or it cannot answer."""
        if self._provider is None:
            raise ListingsUnavailableError
        try:
            listings = await self._provider.search(isin.value)
        except ProviderError as e:
            raise ListingsUnavailableError from e
        return [
            ListingSummary(item.isin, item.exchange, item.ticker, item.name, item.currency)
            for item in listings
            if item.isin == isin
        ]
