"""Command: RefreshValuationLabels recalculates the label board for a set of Symbols.

One batch price load, one save, no event (Grill Decision 15): spec 12 announces label changes.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.ports.outbound.label_board_repository import LabelBoardRepository
from app.valuation.application.results import WindowValuation
from app.valuation.application.window_valuations import GetWindowValuations
from app.valuation.domain.label_board import LabelEntry
from app.valuation.domain.sell_window import SellWindow

BOARD_WINDOW = SellWindow.months(1)


class RefreshValuationLabels:
    def __init__(self, valuations: GetWindowValuations, board: LabelBoardRepository) -> None:
        self._valuations = valuations
        self._board = board

    async def __call__(self, symbol_ids: Sequence[SymbolId]) -> None:
        if not symbol_ids:
            return
        valued = (await self._valuations(symbol_ids, BOARD_WINDOW)).items
        board = await self._board.get()
        board.refresh({s: self._entry(valued.get(s)) for s in symbol_ids})
        await self._board.save(board)

    @staticmethod
    def _entry(valuation: WindowValuation | None) -> LabelEntry | None:
        """None (drop the entry) for a Symbol without prices or without a score."""
        if valuation is None or valuation.score is None or valuation.label is None:
            return None
        return LabelEntry(
            valuation.symbol_id,
            valuation.label,
            valuation.score,
            valuation.period,
            valuation.last_price_date,
        )
