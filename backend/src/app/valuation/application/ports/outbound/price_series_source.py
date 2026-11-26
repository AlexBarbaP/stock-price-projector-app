"""Outbound port: a Symbol's adjusted closes (adapter over marketdata's published interface)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from app.shared_kernel.currency import Currency
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.domain.price_series import PriceSeries


class PriceSeriesSource(Protocol):
    async def full_series(self, symbol_id: SymbolId) -> PriceSeries:
        """Every stored close, oldest first, in one price query.

        Raises `SymbolNotFoundError` for an unknown Symbol and `NoPricesError` when it has none.
        """
        ...


@dataclass(frozen=True, slots=True)
class SymbolSeries:
    """A Symbol's closes and the currency they are quoted in."""

    series: PriceSeries
    currency: Currency


class PriceSeriesBatchSource(Protocol):
    async def full_series_batch(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, SymbolSeries]:
        """Every stored close of every Symbol in one price query. A Symbol with no stored
        prices (or unknown) is absent."""
        ...
