"""Outbound port: transaction scopes of one backfill.

A backfill commits in steps (`backfilling` becomes visible before the provider call; the
result is written in its own transaction), so the use case asks for a scope per step.
"""

from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Protocol

from app.marketdata.application.ports.outbound.price_store import PriceStore
from app.marketdata.application.ports.outbound.settings import MarketDataSettingsReader
from app.marketdata.application.ports.outbound.symbols import SymbolRepository
from app.ports.events import EventPublisher


@dataclass(frozen=True, slots=True)
class BackfillScope:
    """The collaborators of one transaction. Leaving the scope commits it; an exception rolls
    it back."""

    symbols: SymbolRepository
    prices: PriceStore
    publisher: EventPublisher
    settings: MarketDataSettingsReader


class BackfillUnits(Protocol):
    def begin(self) -> AbstractAsyncContextManager[BackfillScope]: ...
