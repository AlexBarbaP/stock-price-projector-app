"""Outbound port: a Symbol's adjusted closes (adapter over marketdata's published interface)."""

from typing import Protocol

from app.shared_kernel.symbol_id import SymbolId
from app.valuation.domain.price_series import PriceSeries


class PriceSeriesSource(Protocol):
    async def full_series(self, symbol_id: SymbolId) -> PriceSeries:
        """Every stored close, oldest first, in one price query.

        Raises `SymbolNotFoundError` for an unknown Symbol and `NoPricesError` when it has none.
        """
        ...
