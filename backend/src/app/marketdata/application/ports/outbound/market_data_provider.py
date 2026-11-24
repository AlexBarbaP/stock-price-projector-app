"""Outbound port: the market data provider (an anti-corruption layer; ticket 03 adds Yahoo)."""

from datetime import date
from typing import Protocol

from app.marketdata.domain.listing import Listing
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.quote import Quote
from app.shared_kernel.isin import ISIN


class MarketDataProvider(Protocol):
    """Raises `ProviderError` or `ProviderUnavailableError` only."""

    async def search(self, query: str) -> list[Listing]: ...

    async def resolve(self, isin: ISIN, exchange: str, ticker: str) -> Listing:
        """The provider's current listing for this ISIN, exchange and ticker."""
        ...

    async def daily_history(self, ticker: str, from_day: date) -> list[PriceBar]: ...

    async def quote(self, ticker: str) -> Quote: ...
