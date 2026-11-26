"""The label-to-announce rule (spec 12, seam 2): hand-worked cases, then the rule over a gap."""

from datetime import date
from uuid import UUID

from app.shared_kernel.symbol_id import SymbolId
from app.valuation.domain.analysis_period import PeriodPreset
from app.valuation.domain.label_announcement import AnnouncedLabel, LabelChange, label_to_announce
from app.valuation.domain.label_board import LabelEntry, ValuationLabelBoard
from app.valuation.domain.valuation import ValuationLabel

ON = ValuationLabel.ON_PRICE
OVER = ValuationLabel.OVERPRICED
UNDER = ValuationLabel.UNDERPRICED
FUND = SymbolId(UUID(int=0x3001))
MON, TUE, WED, THU = (date(2026, 11, d) for d in (23, 24, 25, 26))


def entry(label: ValuationLabel, score: int, day: date) -> LabelEntry:
    return LabelEntry(FUND, label, score, PeriodPreset.ONE_YEAR, day)


def test_an_unchanged_label_announces_nothing() -> None:
    assert label_to_announce(ON, ON) is None


def test_a_first_label_is_announced_silently() -> None:
    assert label_to_announce(None, OVER) is None


def test_a_different_label_announces_old_to_new() -> None:
    assert label_to_announce(ON, OVER) == LabelChange(ON, OVER)


def test_a_score_moving_within_a_label_announces_nothing() -> None:
    board = ValuationLabelBoard([entry(ON, 5, MON)], announced={FUND: AnnouncedLabel(ON, MON)})

    board.record_day(TUE, {FUND: entry(ON, 30, TUE)})

    assert board.announce([FUND]) == ()


def test_a_to_b_to_a_across_a_gap_announces_nothing() -> None:
    board = ValuationLabelBoard([entry(ON, 5, MON)], announced={FUND: AnnouncedLabel(ON, MON)})

    board.record_day(TUE, {FUND: entry(OVER, 40, TUE)})
    board.record_day(WED, {FUND: entry(ON, 10, WED)})

    assert board.announce([FUND]) == ()
    assert board.announced[FUND] == AnnouncedLabel(ON, MON)


def test_a_to_b_to_c_across_a_gap_announces_one_a_to_c() -> None:
    board = ValuationLabelBoard(
        [entry(UNDER, -50, MON)], announced={FUND: AnnouncedLabel(UNDER, MON)}
    )

    board.record_day(TUE, {FUND: entry(ON, 0, TUE)})
    board.record_day(WED, {FUND: entry(OVER, 60, WED)})
    announced = board.announce([FUND])

    assert [(a.symbol_id, a.change, a.score, a.last_price_date) for a in announced] == [
        (FUND, LabelChange(UNDER, OVER), 60, WED)
    ]
    assert board.announce([FUND]) == ()


def test_the_first_label_stored_is_announced_silently_and_remembered() -> None:
    board = ValuationLabelBoard()

    board.record_day(MON, {FUND: entry(OVER, 50, MON)})

    assert board.announce([FUND]) == ()
    assert board.announced[FUND] == AnnouncedLabel(OVER, MON)
    assert board.announcements_changed == frozenset({FUND})


def test_a_day_older_than_the_stored_price_date_is_ignored() -> None:
    board = ValuationLabelBoard([entry(OVER, 50, WED)], announced={FUND: AnnouncedLabel(OVER, WED)})

    board.record_day(TUE, {FUND: entry(ON, 0, TUE)})
    board.record_day(MON, {FUND: None})

    assert board.entries[FUND] == entry(OVER, 50, WED)
    assert board.changed == ()
    assert board.removed == frozenset()


def test_the_same_day_again_replaces_the_entry() -> None:
    board = ValuationLabelBoard([entry(ON, 5, WED)])

    board.record_day(WED, {FUND: entry(ON, 6, WED)})

    assert board.entries[FUND].score == 6


def test_a_no_score_day_drops_the_entry_but_keeps_the_announced_label() -> None:
    board = ValuationLabelBoard([entry(ON, 5, MON)], announced={FUND: AnnouncedLabel(ON, MON)})

    board.record_day(TUE, {FUND: None})

    assert board.removed == frozenset({FUND})
    assert board.announce([FUND]) == ()
    assert board.announced[FUND] == AnnouncedLabel(ON, MON)
    assert board.announcements_changed == frozenset()


def test_a_label_returning_after_a_no_score_spell_is_compared_with_the_last_announced() -> None:
    board = ValuationLabelBoard([entry(ON, 5, MON)], announced={FUND: AnnouncedLabel(ON, MON)})

    board.record_day(TUE, {FUND: None})
    board.record_day(WED, {FUND: entry(OVER, 45, WED)})
    announced = board.announce([FUND])

    assert [(a.change, a.last_price_date) for a in announced] == [(LabelChange(ON, OVER), WED)]
    assert board.announced[FUND] == AnnouncedLabel(OVER, WED)


def test_a_board_loaded_with_an_announced_label_but_no_entry_announces_the_return() -> None:
    board = ValuationLabelBoard(announced={FUND: AnnouncedLabel(UNDER, MON)})

    board.record_day(THU, {FUND: entry(UNDER, -40, THU)})

    assert board.announce([FUND]) == ()
    assert board.announced[FUND] == AnnouncedLabel(UNDER, MON)
    assert board.announcements_changed == frozenset()
