"""Outbound port: the name and ticker of Symbols (answered by the marketdata module)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from app.shared_kernel.symbol_id import SymbolId


@dataclass(frozen=True, slots=True)
class SymbolLabel:
    name: str
    ticker: str


class SymbolNames(Protocol):
    async def labels(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, SymbolLabel]:
        """One call for the batch; a Symbol Market Data does not know is absent."""
        ...
