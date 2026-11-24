"""Outbound port: stored daily adjusted closes (the price history)."""

from collections.abc import Mapping, Sequence
from typing import Protocol

from app.marketdata.domain.price import PriceBar
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.symbol_id import SymbolId


class PriceStore(Protocol):
    async def upsert(self, symbol_id: SymbolId, bars: Sequence[PriceBar]) -> None:
        """Idempotent: one row per (Symbol, day); a repeated day replaces its close.

        One statement for the whole batch.
        """
        ...

    async def delete_all(self, symbol_id: SymbolId) -> None:
        """Drop every stored price of the Symbol."""
        ...

    async def series(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, list[PriceBar]]:
        """One query for all Symbols; each list sorted by day; Symbols with no rows are absent."""
        ...
