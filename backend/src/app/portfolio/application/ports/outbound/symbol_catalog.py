"""Outbound port: which Symbols are tracked (answered by the marketdata module)."""

from collections.abc import Mapping, Sequence
from typing import Protocol

from app.marketdata.application.api import SymbolSummary
from app.shared_kernel.symbol_id import SymbolId


class SymbolCatalog(Protocol):
    async def summaries(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, SymbolSummary]:
        """One query; untracked IDs are absent."""
        ...
