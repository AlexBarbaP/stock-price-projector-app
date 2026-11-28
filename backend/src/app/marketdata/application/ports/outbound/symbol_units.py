"""Outbound port: transaction scopes around the Symbols.

The provider is never called inside a scope (ADR 0027): a use case reads in one scope, calls the
provider, then writes in a second one.
"""

from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Protocol

from app.marketdata.application.ports.outbound.symbol_reader import SymbolReader
from app.marketdata.application.ports.outbound.symbols import SymbolRepository
from app.ports.events import EventPublisher


@dataclass(frozen=True, slots=True)
class SymbolScope:
    """The collaborators of one transaction. Leaving the scope commits it; an error rolls it
    back, the published events with it."""

    symbols: SymbolRepository
    reader: SymbolReader
    publisher: EventPublisher


class SymbolUnits(Protocol):
    def begin(self) -> AbstractAsyncContextManager[SymbolScope]: ...
