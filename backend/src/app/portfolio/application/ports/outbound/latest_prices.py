"""Outbound port: the Latest prices of Symbols (answered by the marketdata module)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId


@dataclass(frozen=True, slots=True)
class MarketPrice:
    """A Symbol's Latest price as the portfolio uses it."""

    price: Money
    as_of: datetime
    data_age: timedelta
    """The Clock's now minus `as_of`, never negative."""


class LatestPrices(Protocol):
    async def latest(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, MarketPrice]:
        """One call for the batch; a Symbol with no price is absent."""
        ...
