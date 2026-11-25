"""A Holding movement: one trade's signed change in shares, as Taxation keeps it."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from app.shared_kernel.symbol_id import SymbolId


@dataclass(frozen=True, slots=True)
class HoldingMovement:
    """Shares a buy added (+) or a sell removed (-) on a trade date. Quantities are `Decimal`.

    `last_event_id` is the UUIDv7 ID of the event that last touched the Transaction: a movement
    only ever yields to a later event."""

    transaction_id: UUID
    symbol_id: SymbolId
    trade_date: date
    shares_change: Decimal
    last_event_id: UUID
