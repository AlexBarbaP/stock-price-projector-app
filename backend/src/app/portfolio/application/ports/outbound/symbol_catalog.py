"""Outbound port: which Symbols are tracked (answered by the marketdata module)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from app.shared_kernel.symbol_id import SymbolId


@dataclass(frozen=True, slots=True)
class CatalogSymbol:
    """What the portfolio shows of a tracked Symbol."""

    symbol_id: SymbolId
    isin: str
    ticker: str
    name: str


class SymbolCatalog(Protocol):
    async def summaries(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, CatalogSymbol]:
        """One query; untracked IDs are absent."""
        ...
