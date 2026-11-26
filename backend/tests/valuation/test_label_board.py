"""The ValuationLabelBoard aggregate (domain seam): what a refresh stores and what it leaves."""

from datetime import date
from uuid import UUID

from app.shared_kernel.symbol_id import SymbolId
from app.valuation.domain.analysis_period import PeriodPreset
from app.valuation.domain.label_board import LabelEntry, ValuationLabelBoard
from app.valuation.domain.valuation import ValuationLabel

A = SymbolId(UUID(int=1))
B = SymbolId(UUID(int=2))
DAY = date(2026, 11, 25)


def entry(symbol: SymbolId, label: ValuationLabel, score: int, day: date = DAY) -> LabelEntry:
    return LabelEntry(symbol, label, score, PeriodPreset.ONE_YEAR, day)


def test_a_first_label_is_stored() -> None:
    board = ValuationLabelBoard()

    board.refresh({A: entry(A, ValuationLabel.ON_PRICE, 5)})

    assert board.entries[A].label is ValuationLabel.ON_PRICE
    assert board.changed == (entry(A, ValuationLabel.ON_PRICE, 5),)


def test_a_refresh_changing_one_label_updates_only_that_entry() -> None:
    a, b = entry(A, ValuationLabel.ON_PRICE, 5), entry(B, ValuationLabel.UNDERPRICED, -50)
    board = ValuationLabelBoard([a, b])

    board.refresh({A: entry(A, ValuationLabel.OVERPRICED, 60), B: b})

    assert board.entries[A].label is ValuationLabel.OVERPRICED
    assert board.entries[B] == b
    assert [e.symbol_id for e in board.changed] == [A]


def test_a_symbol_without_a_score_loses_its_entry() -> None:
    board = ValuationLabelBoard([entry(A, ValuationLabel.ON_PRICE, 5)])

    board.refresh({A: None, B: None})

    assert A not in board.entries
    assert board.removed == {A}
    assert board.changed == ()


def test_the_board_exposes_no_events() -> None:
    board = ValuationLabelBoard()
    board.refresh({A: entry(A, ValuationLabel.ON_PRICE, 5)})

    assert not hasattr(board, "events") and not hasattr(board, "pull_events")
