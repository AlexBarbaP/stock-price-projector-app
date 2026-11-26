"""The ValuationLabelBoard aggregate: one per installation, the current label of each Symbol.

It holds the label, score, period and last price date of the 1-month window per Symbol, and the
announced label: the label last told to the owner and its price date (spec 12). The announced
label outlives the entry: a Symbol without a score loses its entry but keeps its announced label,
so a label that comes back is compared with it. A refresh replaces only the entries
that differ and records what changed so a repository saves exactly that. The board raises no
events (Grill Decision 15); the daily recalculation asks it which label changes to announce.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from types import MappingProxyType

from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.domain.analysis_period import PeriodPreset
from app.valuation.domain.label_announcement import (
    AnnouncedLabel,
    LabelAnnouncement,
    label_to_announce,
)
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
    def __init__(
        self,
        entries: Iterable[LabelEntry] = (),
        announced: Mapping[SymbolId, AnnouncedLabel] | None = None,
    ) -> None:
        self._entries: dict[SymbolId, LabelEntry] = {}
        for entry in entries:
            if entry.symbol_id in self._entries:
                raise InvalidValueError("a Symbol has one entry on the label board")
            self._entries[entry.symbol_id] = entry
        self._announced: dict[SymbolId, AnnouncedLabel] = dict(announced or {})
        self._changed: dict[SymbolId, LabelEntry] = {}
        self._removed: set[SymbolId] = set()
        self._announcements_changed: set[SymbolId] = set()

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

    @property
    def announced(self) -> Mapping[SymbolId, AnnouncedLabel]:
        """The announced label of each Symbol that has one, with or without an entry."""
        return MappingProxyType(self._announced)

    @property
    def announcements_changed(self) -> frozenset[SymbolId]:
        """Symbols whose announced label changed since the board was loaded."""
        return frozenset(self._announcements_changed)

    def refresh(self, results: Mapping[SymbolId, LabelEntry | None]) -> None:
        """Store each Symbol's new entry (the first one included); `None` drops the entry of a
        Symbol that has no score now. Entries that did not change stay untouched."""
        for symbol_id, entry in results.items():
            if entry is None:
                self._drop(symbol_id)
            elif self._entries.get(symbol_id) != entry:
                self._entries[symbol_id] = entry
                self._changed[symbol_id] = entry
                self._removed.discard(symbol_id)

    def record_day(self, trading_day: date, results: Mapping[SymbolId, LabelEntry | None]) -> None:
        """Refresh with a trading day's results, but never backwards: a Symbol whose stored price
        date is newer than `trading_day` keeps its entry (a late or retried day is ignored)."""
        self.refresh(
            {
                symbol_id: entry
                for symbol_id, entry in results.items()
                if (stored := self._entries.get(symbol_id)) is None
                or stored.last_price_date <= trading_day
            }
        )

    def is_newer_than(self, symbol_id: SymbolId, trading_day: date) -> bool:
        """True when the Symbol's stored price date is after `trading_day` (that day is stale)."""
        stored = self._entries.get(symbol_id)
        return stored is not None and stored.last_price_date > trading_day

    def announce(self, symbol_ids: Iterable[SymbolId]) -> tuple[LabelAnnouncement, ...]:
        """The net label changes to tell the owner for these Symbols; each one's current label
        becomes its announced label (only the first label ever stored silently). Symbols without
        an entry are skipped and keep their announced label."""
        announcements: list[LabelAnnouncement] = []
        for symbol_id in dict.fromkeys(symbol_ids):
            entry = self._entries.get(symbol_id)
            if entry is None:
                continue
            last = self._announced.get(symbol_id)
            change = label_to_announce(None if last is None else last.label, entry.label)
            if change is not None:
                announcements.append(
                    LabelAnnouncement(symbol_id, change, entry.score, entry.last_price_date)
                )
            if last is None or last.label != entry.label:
                self._announced[symbol_id] = AnnouncedLabel(entry.label, entry.last_price_date)
                self._announcements_changed.add(symbol_id)
        return tuple(announcements)

    def _drop(self, symbol_id: SymbolId) -> None:
        """A Symbol without a score loses its entry but keeps its announced label (spec 12, Grill
        Decision 10): a label that comes back later is compared with it."""
        if self._entries.pop(symbol_id, None) is not None:
            self._changed.pop(symbol_id, None)
            self._removed.add(symbol_id)
