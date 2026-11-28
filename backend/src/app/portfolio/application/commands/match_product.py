"""Set the Symbol of an Import's Product and remember the choice at once."""

from uuid import UUID

from app.portfolio.application.commands.import_session import ImportPreview, live_import, preview_of
from app.portfolio.application.errors import (
    ProductMatchRefusedError,
    ProductNotFoundError,
    SymbolNotTrackedError,
)
from app.portfolio.application.import_review import ImportReviewer
from app.portfolio.application.ports.outbound.imports import ImportRepository
from app.portfolio.application.ports.outbound.product_mappings import ProductMappingRepository
from app.portfolio.application.ports.outbound.symbol_lookup import SymbolLookup
from app.portfolio.domain.product_matching import ProductMapping
from app.portfolio.domain.transaction import EUR
from app.shared_kernel.clock import Clock
from app.shared_kernel.symbol_id import SymbolId


class SetProductMatch:
    def __init__(
        self,
        imports: ImportRepository,
        lookup: SymbolLookup,
        mappings: ProductMappingRepository,
        reviewer: ImportReviewer,
        clock: Clock,
    ) -> None:
        self._imports = imports
        self._lookup = lookup
        self._mappings = mappings
        self._reviewer = reviewer
        self._clock = clock

    async def __call__(
        self, import_id: UUID, product_key: str, symbol_id: SymbolId
    ) -> ImportPreview:
        """Raises `ImportNotFoundError`, `ImportExpiredError`, `ProductNotFoundError`,
        `SymbolNotTrackedError` or `ProductMatchRefusedError` (non-EUR Product, wrong ISIN)."""
        now = self._clock.now()
        imp = await live_import(self._imports, import_id, now)
        item = next((i for i in imp.products() if i.product_key == product_key), None)
        if item is None:
            raise ProductNotFoundError
        if not item.is_eur:
            raise ProductMatchRefusedError(
                f"{item.product.name} trades in {item.product.currency.code}; "
                "only EUR products can be imported."
            )
        symbol = await self._lookup.get(symbol_id)
        if symbol is None:
            raise SymbolNotTrackedError
        if symbol.isin != item.product.isin.value:
            raise ProductMatchRefusedError("That Symbol has a different ISIN than the product.")
        if symbol.currency != EUR:
            raise ProductMatchRefusedError("That Symbol is not listed in EUR.")
        await self._mappings.save(
            ProductMapping(
                item.source, item.product.isin.value, item.product.exchange_code, symbol_id
            )
        )
        return preview_of(imp, await self._reviewer(imp), now)
