"""Outbound port: is a Symbol referenced by Transactions (answered by the portfolio module)."""

from typing import Protocol

from app.shared_kernel.symbol_id import SymbolId


class SymbolUsage(Protocol):
    async def in_use(self, symbol_id: SymbolId) -> bool:
        """True while at least one Transaction references the Symbol."""
        ...
