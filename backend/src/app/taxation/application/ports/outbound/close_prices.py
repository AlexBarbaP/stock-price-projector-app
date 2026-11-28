"""Outbound port: daily Quoted closes of Symbols (answered by the marketdata module)."""

from collections.abc import Mapping, Sequence
from typing import Protocol

from app.shared_kernel.date_range import DateRange
from app.shared_kernel.symbol_id import SymbolId
from app.taxation.domain.box3_estimate import DatedClose


class ClosePrices(Protocol):
    async def series(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, Sequence[DatedClose]]:
        """One call for the batch; Quoted closes sorted by day, a day without one left out; a
        Symbol with none maps to empty."""
        ...
