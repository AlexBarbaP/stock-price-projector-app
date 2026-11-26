"""Outbound port: the stored adjusted closes of held Symbols (adapter over `MarketdataApi`)."""

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal
from typing import Protocol

from app.shared_kernel.symbol_id import SymbolId


class PriceHistoryReader(Protocol):
    async def max_period_closes(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, Mapping[date, Decimal]]:
        """Every stored adjusted close per Symbol (the Max period), one batch call; a Symbol
        without closes maps to an empty mapping or is absent."""
        ...

    async def history_stamp(self, symbol_ids: Sequence[SymbolId]) -> str | None:
        """A cheap fingerprint of the stored history (each Symbol's first day, last day and row
        count), one aggregate query; changes when closes are added or dropped, a backfill
        included. None when a Symbol has no closes at all."""
        ...
