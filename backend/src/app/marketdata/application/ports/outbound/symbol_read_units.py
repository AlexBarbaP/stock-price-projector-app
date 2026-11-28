"""Outbound port: a read-only scope over the Symbols, for the query side.

Unlike `SymbolUnits` it holds no repository and no event publisher. The provider is never called
inside a scope (ADR 0027).
"""

from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Protocol

from app.marketdata.application.ports.outbound.symbol_reader import SymbolReader


@dataclass(frozen=True, slots=True)
class SymbolReadScope:
    """The collaborators of one read transaction."""

    reader: SymbolReader


class SymbolReadUnits(Protocol):
    def begin(self) -> AbstractAsyncContextManager[SymbolReadScope]: ...
