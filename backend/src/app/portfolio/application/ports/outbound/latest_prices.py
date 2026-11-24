"""Outbound port: the Latest prices of Symbols (answered by the marketdata module)."""

from collections.abc import Mapping, Sequence
from typing import Protocol

from app.marketdata.application.api import LatestPrice
from app.shared_kernel.symbol_id import SymbolId


class LatestPrices(Protocol):
    async def latest(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, LatestPrice]:
        """One call for the batch; a Symbol with no price is absent."""
        ...
