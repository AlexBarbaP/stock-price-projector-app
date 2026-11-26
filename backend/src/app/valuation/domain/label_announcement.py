"""The label-to-announce rule (spec 12, Grill Decisions 2 and 10).

The announced label is the label last told to the owner. A label change is announced as the net
change from it to the current label, so a catch-up gap that went A -> B -> A says nothing and
A -> B -> C says A -> C once. The first label ever stored is announced silently; a label that
comes back after a spell without a score is compared with the last announced one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.shared_kernel.symbol_id import SymbolId
from app.valuation.domain.valuation import ValuationLabel


@dataclass(frozen=True, slots=True)
class AnnouncedLabel:
    """The label last told to the owner for a Symbol, and the price date it was told for."""

    label: ValuationLabel
    last_price_date: date


@dataclass(frozen=True, slots=True)
class LabelChange:
    old: ValuationLabel
    new: ValuationLabel


@dataclass(frozen=True, slots=True)
class LabelAnnouncement:
    """A label change to tell the owner: the Symbol, old -> new, and the score and price date
    of the new label."""

    symbol_id: SymbolId
    change: LabelChange
    score: int
    last_price_date: date


def label_to_announce(
    announced: ValuationLabel | None, current: ValuationLabel
) -> LabelChange | None:
    """None when the label is unchanged or is the first one (silent); else announced -> current."""
    if announced is None or announced == current:
        return None
    return LabelChange(announced, current)
