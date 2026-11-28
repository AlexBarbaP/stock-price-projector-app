"""Outbound port: read-side projections of Symbols (queries never use the repository)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from app.marketdata.application.queries.views import SymbolView
from app.marketdata.domain.listing import ListingKey
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId


@dataclass(frozen=True, slots=True)
class SymbolCursor:
    """Where a page ended: the last Symbol's name and ID."""

    name: str
    symbol_id: SymbolId


class SymbolReader(Protocol):
    async def page(self, *, after: SymbolCursor | None, limit: int) -> list[SymbolView]:
        """By name (ignoring case), then ID (insertion order: IDs are UUIDv7); only rows
        strictly after `after`."""
        ...

    async def get(self, symbol_id: SymbolId) -> SymbolView | None: ...

    async def views(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, SymbolView]:
        """One query; unknown IDs are absent."""
        ...

    async def views_by_isins(self, isins: Sequence[ISIN]) -> Mapping[ISIN, Sequence[SymbolView]]:
        """One query (IN-list); in ID order per ISIN; an ISIN with no Symbol is absent."""
        ...

    async def all_ids(self) -> Sequence[SymbolId]:
        """Every added Symbol's ID, one query."""
        ...

    async def symbol_ids_of_listings(
        self, listings: Sequence[ListingKey]
    ) -> Mapping[ListingKey, SymbolId]:
        """The added Symbol of each listing, one query; absent if none."""
        ...
