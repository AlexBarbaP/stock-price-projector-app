"""Outbound port: the stored delayed quote of each Symbol."""

from collections.abc import Mapping, Sequence
from typing import Protocol

from app.marketdata.domain.quote import Quote
from app.shared_kernel.symbol_id import SymbolId


class QuoteStore(Protocol):
    async def get_many(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, Quote]:
        """One query; Symbols with no stored quote are absent."""
        ...

    async def save_many(self, quotes: Mapping[SymbolId, Quote]) -> None:
        """Replace each Symbol's quote; one statement for the whole batch."""
        ...

    async def delete(self, symbol_id: SymbolId) -> None: ...
