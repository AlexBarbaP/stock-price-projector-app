"""Outbound port: do any Transactions reference a Symbol."""

from typing import Protocol

from app.shared_kernel.symbol_id import SymbolId


class SymbolReferences(Protocol):
    async def any_for(self, symbol_id: SymbolId) -> bool:
        """One existence query."""
        ...
