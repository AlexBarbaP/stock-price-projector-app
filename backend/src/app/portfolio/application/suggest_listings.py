"""Suggest the missing listing of each missing Product of an Import (owner decision, task 14).

Asks the provider on demand only, once per ISIN; the preview itself never asks it.
"""

from collections.abc import Sequence
from uuid import UUID

from app.portfolio.application.commands.import_session import live_import
from app.portfolio.application.errors import MarketDataUnavailableError
from app.portfolio.application.ports.outbound.broker_statement_parser import (
    BrokerStatementParser,
)
from app.portfolio.application.ports.outbound.imports import ImportRepository
from app.portfolio.application.ports.outbound.listing_finder import ListingFinder
from app.portfolio.application.product_matcher import ProductMatcher
from app.portfolio.domain.imports import ImportProduct
from app.portfolio.domain.product_matching import (
    Listing,
    ListingSuggestion,
    MatchState,
    suggest_listing,
)
from app.shared_kernel.clock import Clock

UNAVAILABLE_REASON = "Market data is unavailable right now"


class SuggestListings:
    def __init__(
        self,
        imports: ImportRepository,
        clock: Clock,
        matcher: ProductMatcher,
        parsers: Sequence[BrokerStatementParser],
        finder: ListingFinder,
    ) -> None:
        self._imports = imports
        self._clock = clock
        self._matcher = matcher
        self._parsers = parsers
        self._finder = finder

    async def __call__(self, import_id: UUID) -> tuple[ListingSuggestion, ...]:
        """One per `missing` Product, in Product order. Raises `ImportNotFoundError` or
        `ImportExpiredError`."""
        imp = await live_import(self._imports, import_id, self._clock.now())
        parser = next((p for p in self._parsers if p.format == imp.format), None)
        missing = [m.item for m in await self._matcher(imp) if m.state is MatchState.MISSING]
        asked: dict[str, Sequence[Listing] | None] = {}
        suggestions: list[ListingSuggestion] = []
        for item in missing:
            code = item.product.exchange_code
            exchange = None if parser is None else parser.market_exchange(code)
            if exchange is None:
                suggestions.append(suggest_listing(item, (), None))
                continue
            isin = item.product.isin.value
            if isin not in asked:
                asked[isin] = await self._listings(isin)
            suggestions.append(self._suggestion(item, asked[isin], exchange))
        return tuple(suggestions)

    @staticmethod
    def _suggestion(
        item: ImportProduct, listings: Sequence[Listing] | None, exchange: str
    ) -> ListingSuggestion:
        if listings is None:
            return ListingSuggestion(item.product_key, None, UNAVAILABLE_REASON)
        return suggest_listing(item, listings, exchange)

    async def _listings(self, isin: str) -> Sequence[Listing] | None:
        """The provider's listings, or None when it cannot answer right now."""
        try:
            return await self._finder.listings_of_isin(isin)
        except MarketDataUnavailableError:
            return None
