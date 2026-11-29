"""Seam 1 (spec 14 ticket 07): the month detail `plan_withdrawals` adds for the plan screens.

Base amount, Still to withdraw at start, Months left, Carried in (pinned on the design's worked
example), Not covered, the dividends
split, Not needed ETFs, the label and score on each sale and skip, Previous shares, and past
months that keep the label they had. Every expected value is worked out by hand from the
common setup of spec 10 (target 12,000, today 2026-10-15, A at a limit of 50.00).
"""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from uuid import UUID

from app.shared_kernel.currency import Currency
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.domain.plan import (
    NotNeededEtf,
    PlanHolding,
    PlanInputs,
    WithdrawnInMonth,
    plan_withdrawals,
)
from app.withdrawal.domain.portfolio_label import LabelThresholds, ValuationLabel, ValuationScaling

EUR = Currency("EUR")
A = SymbolId(UUID("00000000-0000-7000-8000-00000000000a"))
B = SymbolId(UUID("00000000-0000-7000-8000-00000000000b"))
C = SymbolId(UUID("00000000-0000-7000-8000-00000000000c"))
OCTOBER_15 = date(2026, 10, 15)


def eur(text: str) -> Money:
    return Money(Decimal(text), EUR)


def etf(symbol_id: SymbolId, score: int, shares: str, value: str, high: str) -> PlanHolding:
    return PlanHolding(
        symbol_id=symbol_id,
        shares=Decimal(shares),
        value=eur(value),
        score=score,
        label=LabelThresholds().classify(score),
        high_target=eur(high),
    )


def inputs(
    *holdings: PlanHolding,
    today: date = OCTOBER_15,
    withdrawn: tuple[WithdrawnInMonth, ...] = (WithdrawnInMonth(9, eur("9000")),),
    dividends_count: bool = True,
) -> PlanInputs:
    return PlanInputs(
        today=today,
        target=eur("12000"),
        withdrawn=withdrawn,
        dividends_count=dividends_count,
        holdings=holdings or (etf(A, 0, "1000", "50000", "50.00"),),
        thresholds=LabelThresholds(),
        scaling=ValuationScaling(),
    )


def test_each_planned_month_explains_its_amount() -> None:
    """E2 at on price x0.75: October 3,000 left over 3 months, base 1,000.00, 15 shares sell all
    of its 750.00; November 2,250 over 2, base 1,125.00, amount 843.75, 16 shares leave 43.75
    unsold, which December carries in; December 1,450 over 1, 21 shares leave 37.50."""
    plan = plan_withdrawals(inputs())

    oct_, nov, dec = plan.months[9:]
    assert [m.still_to_withdraw_at_start for m in (oct_, nov, dec)] == [
        eur("3000.00"),
        eur("2250.00"),
        eur("1450.00"),
    ]
    assert [m.months_left for m in (oct_, nov, dec)] == [3, 2, 1]
    assert [m.base_amount for m in (oct_, nov, dec)] == [
        eur("1000.00"),
        eur("1125.00"),
        eur("1450.00"),
    ]
    assert [m.carried_in for m in (oct_, nov, dec)] == [eur("0"), eur("0"), eur("43.75")]
    assert [m.not_covered for m in (oct_, nov, dec)] == [eur("0"), eur("43.75"), eur("37.50")]
    assert {(m.portfolio_label, m.multiplier) for m in (oct_, nov, dec)} == {
        (ValuationLabel.ON_PRICE, Decimal("0.75"))
    }


NOVEMBER_21 = date(2026, 11, 21)


def design(score: int, today: date = NOVEMBER_21) -> PlanInputs:
    """The withdrawal design's worked example: target 24,000; 11,232.24 in sales and 250.00 in
    dividends before November; 2,717.76 recorded on 3 November. One ETF with a limit of 98.82,
    so November's 1,976.40 still to sell is exactly 20 shares."""
    return PlanInputs(
        today=today,
        target=eur("24000"),
        withdrawn=(
            WithdrawnInMonth(10, eur("11232.24"), eur("250.00")),
            WithdrawnInMonth(11, eur("2717.76")),
        ),
        dividends_count=True,
        holdings=(etf(A, score, "100", "9882", "98.82"),),
        thresholds=LabelThresholds(),
        scaling=ValuationScaling(),
    )


ON_PRICE_18 = 18
UNDERPRICED_36 = -36


def test_main_design_december_carries_in_nothing() -> None:
    """Main: November 12,517.76 over 2, base 6,258.88, x0.75 = 4,694.16, less 2,717.76 recorded
    leaves 1,976.40, all planned; so nothing is unsold and December (base 7,823.60) shows no
    Shortfall spread."""
    plan = plan_withdrawals(design(ON_PRICE_18))

    november, december = plan.months[10:]
    assert november.still_to_withdraw_at_start == eur("12517.76")
    assert (november.base_amount, november.amount) == (eur("6258.88"), eur("4694.16"))
    assert november.still_to_sell == eur("1976.40")
    assert november.planned_proceeds == eur("1976.40")
    assert december.base_amount == eur("7823.60")
    assert december.carried_in == eur("0")


def test_nothing_to_sell_design_carries_november_unsold_amount_into_december() -> None:
    """Nothing to sell: November was planned at 4,694.16 (on price) and prices fell to
    underpriced (-36, x0); of what November meant to take, 4,694.16 - 2,717.76 = 1,976.40 is
    unsold and moves into December, whose base is everything still to withdraw (9,800.00)."""
    main = plan_withdrawals(design(ON_PRICE_18))

    plan = plan_withdrawals(design(UNDERPRICED_36), previous=main)

    november, december = plan.months[10:]
    assert (november.amount, november.base_amount) == (eur("0.00"), eur("6258.88"))
    assert december.base_amount == eur("9800.00")
    assert december.carried_in == eur("1976.40")


def test_a_later_plan_in_the_month_keeps_what_the_month_meant_to_take() -> None:
    main = plan_withdrawals(design(ON_PRICE_18))
    nothing = plan_withdrawals(design(UNDERPRICED_36), previous=main)

    again = plan_withdrawals(design(UNDERPRICED_36, today=date(2026, 11, 24)), previous=nothing)

    assert again.months[11].carried_in == eur("1976.40")


def test_a_past_month_carries_in_its_unsold_amount_from_the_plan_that_planned_it() -> None:
    """On 1 December November is past: its 4,694.16 came from the November plans, 2,717.76 was
    withdrawn, so December carries in 1,976.40."""
    main = plan_withdrawals(design(ON_PRICE_18))
    nothing = plan_withdrawals(design(UNDERPRICED_36), previous=main)

    december = plan_withdrawals(
        design(UNDERPRICED_36, today=date(2026, 12, 1)), previous=nothing
    ).months[11]

    assert december.carried_in == eur("1976.40")
    assert december.base_amount == eur("9800.00")


def test_nothing_is_carried_in_when_no_plan_planned_the_month_before() -> None:
    """Without an earlier plan the past month's amount is unknown, and a current month at x0
    meant to take nothing: neither carries anything in."""
    december = plan_withdrawals(design(UNDERPRICED_36, today=date(2026, 12, 1))).months[11]
    nothing = plan_withdrawals(design(UNDERPRICED_36)).months[11]

    assert december.carried_in == eur("0")
    assert nothing.carried_in == eur("0")


def test_january_carries_in_nothing() -> None:
    plan = plan_withdrawals(inputs(today=date(2026, 1, 10), withdrawn=()))

    assert plan.months[0].carried_in == eur("0")
    assert plan.months[0].base_amount == eur("1000.00")


def test_a_past_month_has_no_planning_detail_without_an_earlier_plan() -> None:
    september = plan_withdrawals(inputs()).months[8]

    assert september.portfolio_label is None
    assert september.multiplier is None
    assert september.base_amount is None
    assert september.still_to_withdraw_at_start is None
    assert september.months_left is None
    assert september.carried_in is None
    assert september.not_covered is None
    assert september.not_needed is None


def test_withdrawn_splits_into_sales_and_counted_dividends() -> None:
    withdrawn = (WithdrawnInMonth(9, eur("8750"), eur("250")),)

    counted = plan_withdrawals(inputs(withdrawn=withdrawn))
    not_counted = plan_withdrawals(inputs(withdrawn=withdrawn, dividends_count=False))

    september = counted.months[8]
    assert (september.withdrawn_sales, september.withdrawn_dividends) == (
        eur("8750"),
        eur("250"),
    )
    assert counted.dividends_included == eur("250")
    assert not_counted.months[8].withdrawn_dividends == eur("0")
    assert not_counted.months[8].withdrawn_sales == eur("8750")
    assert not_counted.dividends_included == eur("0")


def test_sales_and_skips_carry_the_label_and_score_and_unneeded_etfs_are_listed() -> None:
    """A +60 and B +40 weigh to +59, overpriced x1.5: October's 1,500 is exactly 30 shares of A,
    so B is not needed; C at -50 is skipped as underpriced."""
    plan = plan_withdrawals(
        inputs(
            etf(A, 60, "1000", "50000", "50.00"),
            etf(B, 40, "100", "4000", "40.00"),
            etf(C, -50, "10", "400", "39.00"),
        )
    )

    october = plan.months[9]
    assert [(s.symbol_id, s.shares, s.label, s.score) for s in october.sales] == [
        (A, Decimal(30), ValuationLabel.OVERPRICED, 60)
    ]
    assert [(k.symbol_id, k.label, k.score) for k in october.skipped] == [
        (C, ValuationLabel.UNDERPRICED, -50)
    ]
    assert october.not_needed == (NotNeededEtf(B, ValuationLabel.OVERPRICED, 40),)


def test_a_past_month_keeps_the_label_it_had_when_today_label_changes() -> None:
    """October planned at on price x0.75 (base 1,000.00); in November the portfolio is
    overpriced, yet October stays on price."""
    october_plan = plan_withdrawals(inputs())
    november_inputs = inputs(
        etf(A, 60, "1000", "50000", "50.00"),
        today=date(2026, 11, 3),
        withdrawn=(WithdrawnInMonth(9, eur("9000")), WithdrawnInMonth(10, eur("750"))),
    )

    november_plan = plan_withdrawals(november_inputs, previous=october_plan)

    october, november = november_plan.months[9:11]
    assert (october.portfolio_label, october.multiplier, october.base_amount) == (
        ValuationLabel.ON_PRICE,
        Decimal("0.75"),
        eur("1000.00"),
    )
    assert (november.portfolio_label, november.multiplier) == (
        ValuationLabel.OVERPRICED,
        Decimal("1.5"),
    )
    assert november_plan.months[8].portfolio_label is None


def test_a_changed_share_count_remembers_the_previous_one() -> None:
    """At on price the months sell 15, 16 and 21 shares. At +60 (x1.5) October sells 30,
    November 1,500 x 1.5 / 2 = 1,125 -> 22, December the 400 left -> 8; each is marked with the
    earlier count. The same inputs again mark nothing."""
    before = plan_withdrawals(inputs())
    after = plan_withdrawals(inputs(etf(A, 60, "1000", "50000", "50.00")), previous=before)
    same = plan_withdrawals(inputs(), previous=before)

    assert [m.sales[0].previous_shares for m in after.months[9:]] == [
        Decimal(15),
        Decimal(16),
        Decimal(21),
    ]
    assert [m.sales[0].shares for m in after.months[9:]] == [Decimal(30), Decimal(22), Decimal(8)]
    assert [m.sales[0].previous_shares for m in same.months[9:]] == [None, None, None]


def test_carried_in_never_exceeds_what_is_still_to_withdraw_after_the_target_is_cut() -> None:
    """The owner cuts the target to what is already withdrawn (14,200.00) after the first plan
    of November froze its Opening amount at 4,694.16: December has nothing left to withdraw, so
    it carries in nothing, not the 1,976.40 the cut removed on purpose (review 07-r2 N8)."""
    main = plan_withdrawals(design(ON_PRICE_18))
    cut = replace(design(ON_PRICE_18, today=date(2026, 11, 24)), target=eur("14200"))

    december = plan_withdrawals(cut, previous=main).months[11]

    assert december.still_to_withdraw_at_start == eur("0.00")
    assert december.carried_in == eur("0.00")


def test_a_cut_target_leaves_the_carried_in_that_is_still_to_withdraw() -> None:
    """A smaller cut (to 15,000.00) leaves 800.00 still to withdraw in December: of the 1,976.40
    the month meant to take, only that much is carried in."""
    main = plan_withdrawals(design(ON_PRICE_18))
    cut = replace(design(ON_PRICE_18, today=date(2026, 11, 24)), target=eur("15000"))

    december = plan_withdrawals(cut, previous=main).months[11]

    assert december.carried_in == december.still_to_withdraw_at_start
    assert december.carried_in == eur("800.00")


def test_a_past_months_unsold_amount_is_capped_at_what_is_still_to_withdraw_too() -> None:
    """On 1 December, with the target cut to 14,200.00 since November's plans, nothing is left
    to withdraw, so nothing is carried in."""
    main = plan_withdrawals(design(ON_PRICE_18))
    cut = replace(design(ON_PRICE_18, today=date(2026, 12, 1)), target=eur("14200"))

    december = plan_withdrawals(cut, previous=main).months[11]

    assert december.carried_in == eur("0.00")
