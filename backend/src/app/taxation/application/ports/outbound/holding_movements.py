"""Ports of the holding movement projection."""

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal
from typing import Protocol
from uuid import UUID

from app.shared_kernel.symbol_id import SymbolId
from app.taxation.domain.holding_movement import HoldingMovement


class HoldingMovementRepository(Protocol):
    """Writes of the projection. Every write yields to a movement that a later event (a greater
    event ID) already touched, and to a tombstone."""

    async def upsert(self, movements: Sequence[HoldingMovement]) -> None:
        """Insert the movements, or replace the ones whose Transaction a later event has not
        touched. One statement, however many movements."""
        ...

    async def clear(self, transaction_id: UUID, event_id: UUID) -> None:
        """The Transaction is no longer a buy or sell: zero its movement, if it has one."""
        ...

    async def tombstone(self, movements: Sequence[HoldingMovement]) -> None:
        """The Transactions were deleted: drop their shares and leave a tombstone that ignores
        every later edit."""
        ...


class SharesHeldReader(Protocol):
    """Read port: shares held per Symbol, from the movements."""

    async def shares_before(self, day: date) -> Mapping[SymbolId, Decimal]:
        """Shares held per Symbol from trades dated strictly before `day`; Symbols with no
        shares left are absent. One query."""
        ...

    async def first_year(self) -> int | None:
        """The year of the earliest movement (tombstones excluded), or `None` when there is
        none. One `min()` query."""
        ...
