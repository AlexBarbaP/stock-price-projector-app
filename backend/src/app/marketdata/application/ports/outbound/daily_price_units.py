"""Outbound port: transaction scopes of the daily price job.

Every provider call happens outside a scope (ADR 0027); each trading day's run writes its prices,
its job run and its events in one scope.
"""

from collections.abc import Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Protocol

from app.marketdata.application.ports.outbound.job_runs import JobRunRepository
from app.marketdata.application.ports.outbound.price_store import PriceStore
from app.marketdata.application.ports.outbound.settings import MarketDataSettingsReader
from app.marketdata.application.queries.views import SymbolView
from app.ports.events import EventPublisher
from app.shared_kernel.symbol_id import SymbolId


class SymbolLister(Protocol):
    """The part of `SymbolReader` the daily job needs."""

    async def views(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, SymbolView]: ...

    async def all_ids(self) -> Sequence[SymbolId]: ...


@dataclass(frozen=True, slots=True)
class DailyPriceScope:
    """The collaborators of one transaction. Leaving the scope commits it."""

    symbols: SymbolLister
    prices: PriceStore
    job_runs: JobRunRepository
    settings: MarketDataSettingsReader
    publisher: EventPublisher


class DailyPriceUnits(Protocol):
    def begin(self) -> AbstractAsyncContextManager[DailyPriceScope]: ...
