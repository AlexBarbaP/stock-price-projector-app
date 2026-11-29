"""Outbound port: read the stored quote and last adjusted close of many Symbols at once."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.quote import Quote
from app.shared_kernel.symbol_id import SymbolId


@dataclass(frozen=True, slots=True)
class PriceReading:
    quote: Quote | None
    close: PriceBar | None
    """The last stored adjusted close."""


class PriceReader(Protocol):
    async def readings(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, PriceReading]:
        """One query for any number of Symbols; a Symbol with neither is absent."""
        ...

    async def oldest_as_of(self) -> datetime | None:
        """One aggregate query: the oldest, over every Symbol that has a price, of the as-of time
        of its newer of quote and close; `None` when no Symbol has a price."""
        ...
