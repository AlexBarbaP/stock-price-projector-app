"""The price-history stamp: the cache-key part of a Longevity projection that says which stored
history it was run on."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from app.shared_kernel.symbol_id import SymbolId


@dataclass(frozen=True, slots=True)
class SymbolHistoryStamp:
    """One held Symbol's first day, last day and row count of stored closes."""

    symbol_id: SymbolId
    first_day: date
    last_day: date
    count: int


@dataclass(frozen=True, slots=True, init=False)
class HistoryStamp:
    """A new close or a backfill changes it, so a cached projection never outlives the history it
    was run on. Equal whatever the order the Symbols were given in."""

    entries: tuple[SymbolHistoryStamp, ...]

    def __init__(self, entries: Iterable[SymbolHistoryStamp]) -> None:
        object.__setattr__(self, "entries", tuple(sorted(entries, key=lambda e: str(e.symbol_id))))
