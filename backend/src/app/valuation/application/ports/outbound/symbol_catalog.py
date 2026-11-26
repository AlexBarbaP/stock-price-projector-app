"""Outbound port: which Symbols are added, and their names (adapter over marketdata's API)."""

from collections.abc import Mapping, Sequence
from typing import Protocol

from app.shared_kernel.symbol_id import SymbolId


class SymbolCatalog(Protocol):
    async def added_symbol_ids(self) -> Sequence[SymbolId]:
        """Every added Symbol's ID, one query."""
        ...

    async def names(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, str]:
        """One query; an unknown Symbol is absent."""
        ...
