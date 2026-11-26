"""Outbound port: the stored close of Symbols on one trading day (adapter over `MarketdataApi`)."""

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Protocol

from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId


class CloseOnDayReader(Protocol):
    async def closes_on(
        self, symbol_ids: Sequence[SymbolId], day: date
    ) -> Mapping[SymbolId, Money]:
        """The adjusted close of each Symbol on `day`, one batch call; a Symbol with no close
        that day is absent."""
        ...
