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
