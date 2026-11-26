"""The ValuationLabelBoard aggregate: one per installation, the current label of each Symbol.

It holds the label, score, period and last price date of the 1-month window per Symbol. A refresh
replaces only the entries that differ and records what changed so a repository saves exactly
that. The board raises no events (Grill Decision 15): spec 12 announces label changes.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from types import MappingProxyType

from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.domain.analysis_period import PeriodPreset
from app.valuation.domain.valuation import SCORE_LIMIT, ValuationLabel


@dataclass(frozen=True, slots=True)
class LabelEntry:
    """A Symbol's current label and score for a period, as of the last price date."""

    symbol_id: SymbolId
    label: ValuationLabel
    score: int
    period: PeriodPreset
    last_price_date: date

    def __post_init__(self) -> None:
        if not -SCORE_LIMIT <= self.score <= SCORE_LIMIT:
            raise InvalidValueError(f"a label score must be within -100..100, got {self.score}")


class ValuationLabelBoard:
    def __init__(self, entries: Iterable[LabelEntry] = ()) -> None:
        self._entries: dict[SymbolId, LabelEntry] = {}
        for entry in entries:
            if entry.symbol_id in self._entries:
                raise InvalidValueError("a Symbol has one entry on the label board")
            self._entries[entry.symbol_id] = entry
        self._changed: dict[SymbolId, LabelEntry] = {}
        self._removed: set[SymbolId] = set()

    @property
    def entries(self) -> Mapping[SymbolId, LabelEntry]:
        return MappingProxyType(self._entries)

    @property
    def changed(self) -> tuple[LabelEntry, ...]:
        """Entries stored or replaced since the board was loaded."""
        return tuple(self._changed.values())

    @property
    def removed(self) -> frozenset[SymbolId]:
        """Symbols whose entry was dropped since the board was loaded."""
        return frozenset(self._removed)

    def refresh(self, results: Mapping[SymbolId, LabelEntry | None]) -> None:
        """Store each Symbol's new entry (the first one included); `None` drops the entry of a
        Symbol that has no score now. Entries that did not change stay untouched."""
        for symbol_id, entry in results.items():
            if entry is None:
                if self._entries.pop(symbol_id, None) is not None:
                    self._changed.pop(symbol_id, None)
                    self._removed.add(symbol_id)
            elif self._entries.get(symbol_id) != entry:
                self._entries[symbol_id] = entry
                self._changed[symbol_id] = entry
                self._removed.discard(symbol_id)
