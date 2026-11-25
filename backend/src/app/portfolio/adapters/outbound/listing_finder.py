"""`ListingFinder` over marketdata's published interface."""

from collections.abc import Sequence

from app.marketdata.application.api import ListingsUnavailableError, MarketdataApi
from app.portfolio.application.errors import MarketDataUnavailableError
from app.portfolio.domain.product_matching import Listing
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.isin import ISIN


class MarketdataListingFinder:
    def __init__(self, marketdata: MarketdataApi) -> None:
        self._marketdata = marketdata

    async def listings_of_isin(self, isin: str) -> Sequence[Listing]:
        try:
            valid = ISIN(isin)
        except InvalidValueError:
            return []  # a malformed ISIN has no listing
        try:
            found = await self._marketdata.listings_of_isin(valid)
        except ListingsUnavailableError as e:
            raise MarketDataUnavailableError from e
        return [Listing(s.isin.value, s.exchange, s.ticker, s.name, s.currency) for s in found]
