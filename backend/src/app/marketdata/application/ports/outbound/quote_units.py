"""Outbound port: transaction scopes of a quote refresh.

The provider is never called inside a scope (ADR 0027): a refresh reads in one scope, calls the
provider, then writes and reads the latest prices in a second one.
"""

from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Protocol

from app.marketdata.application.ports.outbound.price_reader import PriceReader
from app.marketdata.application.ports.outbound.quote_store import QuoteStore
from app.marketdata.application.ports.outbound.settings import MarketDataSettingsReader
from app.marketdata.application.ports.outbound.symbol_reader import SymbolReader


@dataclass(frozen=True, slots=True)
class QuoteScope:
    """The collaborators of one transaction. Leaving the scope commits it."""

    symbols: SymbolReader
    quotes: QuoteStore
    prices: PriceReader
    settings: MarketDataSettingsReader


class QuoteUnits(Protocol):
    def begin(self) -> AbstractAsyncContextManager[QuoteScope]: ...
