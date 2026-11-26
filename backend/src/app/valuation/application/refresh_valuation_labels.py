"""Command: RefreshValuationLabels recalculates the label board for a set of Symbols.

One batch price load, one save, no event (Grill Decision 15): spec 12 announces label changes.
On a daily run the daily recalculation owns the board, so the models run once per day.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence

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

    async def __call__(
        self, symbol_ids: Sequence[SymbolId], *, owned_by_daily_run: Collection[SymbolId] = ()
    ) -> None:
        """Refresh the Symbols. `owned_by_daily_run` are those priced by the daily job, whose
        `DailyPricesUpdated` recalculates each day: they are left to it unless they have no board
        entry yet (the catch-up of a Symbol priced before the board existed)."""
        board = await self._board.get()
        todo = [s for s in symbol_ids if s not in owned_by_daily_run or s not in board.entries]
        if not todo:
            return
        valued = (await self._valuations(todo, BOARD_WINDOW)).items
        board.refresh({s: label_entry(valued.get(s)) for s in todo})
        await self._board.save(board)


def label_entry(valuation: WindowValuation | None) -> LabelEntry | None:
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
