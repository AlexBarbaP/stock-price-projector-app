"""Published application interface of the marketdata module, and its events.

Other modules may import only this file.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import ClassVar, Protocol
from uuid import UUID

from app.marketdata.domain.symbol import BackfillState
from app.ports.events import DomainEvent
from app.shared_kernel.currency import Currency
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId


@dataclass(frozen=True, slots=True)
class SymbolSummary:
    symbol_id: SymbolId
    isin: ISIN
    exchange: str
    ticker: str
    name: str
    currency: Currency
    backfill_state: BackfillState


class SymbolAdded(DomainEvent):
    """A Symbol was added. Payload: IDs and listing codes only."""

    event_type: ClassVar[str] = "marketdata.SymbolAdded"
    symbol_id: UUID
    isin: str
    exchange: str
    ticker: str


class SymbolRemoved(DomainEvent):
    event_type: ClassVar[str] = "marketdata.SymbolRemoved"
    symbol_id: UUID


class MarketdataApi(Protocol):
    async def symbol_summaries(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, SymbolSummary]:
        """One query; unknown IDs are absent."""
        ...

    async def added_symbol_ids(self) -> Sequence[SymbolId]:
        """Every added Symbol's ID, one query."""
        ...
