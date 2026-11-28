"""Match the Products of an Import to tracked Symbols: one Symbol lookup and one mapping read."""

from collections.abc import Sequence

from app.portfolio.application.ports.outbound.broker_statement_parser import (
    BrokerStatementParser,
)
from app.portfolio.application.ports.outbound.product_mappings import ProductMappingRepository
from app.portfolio.application.ports.outbound.symbol_lookup import SymbolLookup
from app.portfolio.domain.imports import Import
from app.portfolio.domain.product_matching import ProductMatch, match_product


class ProductMatcher:
    def __init__(
        self,
        parsers: Sequence[BrokerStatementParser],
        lookup: SymbolLookup,
        mappings: ProductMappingRepository,
    ) -> None:
        self._parsers = parsers
        self._lookup = lookup
        self._mappings = mappings

    async def __call__(self, imp: Import) -> tuple[ProductMatch, ...]:
        items = imp.products()
        if not items:
            return ()
        parser = next((p for p in self._parsers if p.format == imp.format), None)
        candidates = await self._lookup.find_by_isins([i.product.isin.value for i in items])
        remembered = await self._mappings.remembered(items)
        return tuple(
            match_product(
                item,
                remembered.get(item.product_key),
                candidates.get(item.product.isin.value, ()),
                None if parser is None else parser.market_exchange(item.product.exchange_code),
            )
            for item in items
        )
