"""Outbound port: tracked Symbols by ISIN or ID (answered by the marketdata module)."""

from collections.abc import Mapping, Sequence
from typing import Protocol

from app.portfolio.domain.product_matching import Candidate
from app.shared_kernel.symbol_id import SymbolId


class SymbolLookup(Protocol):
    async def find_by_isins(self, isins: Sequence[str]) -> Mapping[str, Sequence[Candidate]]:
        """One batched call; an ISIN with no tracked Symbol is absent."""
        ...

    async def get(self, symbol_id: SymbolId) -> Candidate | None:
        """The tracked Symbol, or None."""
        ...
