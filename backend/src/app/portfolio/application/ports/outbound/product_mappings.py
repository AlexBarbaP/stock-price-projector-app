"""Outbound port: the store of Product mappings."""

from collections.abc import Mapping, Sequence
from typing import Protocol

from app.portfolio.domain.imports import ImportProduct
from app.portfolio.domain.product_matching import ProductMapping
from app.shared_kernel.symbol_id import SymbolId


class ProductMappingRepository(Protocol):
    async def remembered(self, items: Sequence[ImportProduct]) -> Mapping[str, SymbolId]:
        """One query; the remembered Symbol per `product_key`, absent when none."""
        ...

    async def save(self, mapping: ProductMapping) -> None:
        """Insert, or replace the Symbol of the same source + ISIN + exchange code."""
        ...
