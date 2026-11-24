"""Outbound port: the store of Symbols (commands load aggregates through it)."""

from typing import Protocol

from app.marketdata.domain.symbol import Symbol
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId


class SymbolRepository(Protocol):
    async def add(self, symbol: Symbol) -> None:
        """Raises `SymbolAlreadyAddedError` when the listing is already stored."""
        ...

    async def get(self, symbol_id: SymbolId, *, for_update: bool = False) -> Symbol | None:
        """`for_update` locks the row until the scope ends, so a concurrent removal waits."""
        ...

    async def update(self, symbol: Symbol) -> None:
        """Write the Symbol's current state (backfill progress)."""
        ...

    async def listing_exists(self, isin: ISIN, exchange: str, ticker: str) -> bool: ...

    async def delete(self, symbol_id: SymbolId) -> bool:
        """True when a Symbol was deleted."""
        ...
