"""Outbound port: the provider's listings of an ISIN (answered by the marketdata module)."""

from collections.abc import Sequence
from typing import Protocol

from app.portfolio.domain.product_matching import Listing


class ListingFinder(Protocol):
    async def listings_of_isin(self, isin: str) -> Sequence[Listing]:
        """One provider search. Raises `MarketDataUnavailableError` when it cannot answer."""
        ...
