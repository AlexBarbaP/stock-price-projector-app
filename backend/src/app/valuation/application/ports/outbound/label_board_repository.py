"""Outbound ports of the label board: the repository (commands) and the reader (queries)."""

from collections.abc import Sequence
from typing import Protocol

from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.results import SymbolLabelView
from app.valuation.domain.label_board import ValuationLabelBoard


class LabelBoardRepository(Protocol):
    async def get(self) -> ValuationLabelBoard:
        """The board, every entry, in one query."""
        ...

    async def save(self, board: ValuationLabelBoard) -> None:
        """Store the board's changed entries and changed announced labels in one statement and
        delete its removed ones in one more (only when there are some); an unchanged board
        writes nothing."""
        ...


class LabelBoardReader(Protocol):
    async def read(
        self, symbol_ids: Sequence[SymbolId], *, after: SymbolId | None, limit: int | None
    ) -> Sequence[SymbolLabelView]:
        """Entries of the given Symbols ordered by Symbol ID, after `after`, at most `limit`
        (all when None); one query."""
        ...
