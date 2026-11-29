"""Seam 1: the pure planning function `plan_withdrawals` (spec 10, Grill Decision 9).

Every expected value below is typed in by hand from the worked examples E1-E8 in the spec.
"""

from datetime import date
from decimal import Decimal
from uuid import UUID

from app.shared_kernel.currency import Currency
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.domain.plan import (
    NothingToSellReason,
    PlanHolding,
    PlanInputs,
    PlanMonth,
    PlanMonthKind,
    SkipReason,
    WithdrawnInMonth,
    plan_withdrawals,
)
from app.withdrawal.domain.portfolio_label import LabelThresholds, ValuationLabel, ValuationScaling

EUR = Currency("EUR")
A = SymbolId(UUID("00000000-0000-7000-8000-00000000000a"))
B = SymbolId(UUID("00000000-0000-7000-8000-00000000000b"))
C = SymbolId(UUID("00000000-0000-7000-8000-00000000000c"))


def eur(text: str) -> Money:
    return Money(Decimal(text), EUR)


def label_for(score: int) -> ValuationLabel:
    return LabelThresholds().classify(score)


def etf_a(score: int) -> PlanHolding:
    """ETF A of the common setup: 1,000 shares, latest price 50, 1-month high target 50.00."""
    return PlanHolding(
        symbol_id=A,
        shares=Decimal(1000),
        value=eur("50000"),
        score=score,
        label=label_for(score),
        high_target=eur("50.00"),
    )


def common(
    score: int,
    *,
    scaling: ValuationScaling | None = None,
    withdrawn: tuple[WithdrawnInMonth, ...] | None = None,
    dividends_count: bool = True,
) -> PlanInputs:
    """Common setup: target 12,000, today 2026-10-15, 9,000 withdrawn before October."""
    return PlanInputs(
        today=date(2026, 10, 15),
        target=eur("12000"),
        withdrawn=withdrawn or (WithdrawnInMonth(month=9, sales=eur("9000")),),
        dividends_count=dividends_count,
        holdings=(etf_a(score),),
        thresholds=LabelThresholds(),
        scaling=scaling or ValuationScaling(),
    )


def _skips(month: PlanMonth) -> list[tuple[SymbolId, SkipReason]]:
    return [(k.symbol_id, k.reason) for k in month.skipped]


def sales_of(month: PlanMonth) -> list[tuple[SymbolId, Decimal, Money]]:
    return [(s.symbol_id, s.shares, s.limit_price) for s in month.sales]


def test_e1_even_spread_at_on_price() -> None:
    plan = plan_withdrawals(common(0, scaling=ValuationScaling(on_price=Decimal(1))))

    oct_, nov, dec = plan.months[9:]
    for month in (oct_, nov, dec):
        assert month.amount == eur("1000.00")
        assert sales_of(month) == [(A, Decimal(20), eur("50.00"))]
    assert plan.projected_year_end == eur("12000.00")


def test_e2_on_price_whole_shares_with_remainder() -> None:
    plan = plan_withdrawals(common(0))

    oct_, nov, dec = plan.months[9:]
    assert (oct_.amount, sales_of(oct_)) == (eur("750.00"), [(A, Decimal(15), eur("50.00"))])
    assert (nov.amount, sales_of(nov)) == (eur("843.75"), [(A, Decimal(16), eur("50.00"))])
    assert nov.planned_proceeds == eur("800.00")
    assert nov.shortfall == eur("43.75")
    assert (dec.amount, sales_of(dec)) == (eur("1087.50"), [(A, Decimal(21), eur("50.00"))])
    assert dec.planned_proceeds == eur("1050.00")
    assert plan.projected_year_end == eur("11600.00")


def test_e3_overpriced_scales_the_amount_up() -> None:
    plan = plan_withdrawals(common(60))

    assert plan.portfolio_label is ValuationLabel.OVERPRICED
    assert plan.multiplier == Decimal("1.5")
    oct_, nov, dec = plan.months[9:]
    assert (oct_.amount, sales_of(oct_)) == (eur("1500.00"), [(A, Decimal(30), eur("50.00"))])
    assert (nov.amount, sales_of(nov)) == (eur("1125.00"), [(A, Decimal(22), eur("50.00"))])
    assert (dec.amount, sales_of(dec)) == (eur("400.00"), [(A, Decimal(8), eur("50.00"))])
    assert plan.projected_year_end == eur("12000.00")
    assert plan.shortfall == eur("0")


def test_e6_portfolio_underpriced_sells_nothing() -> None:
    plan = plan_withdrawals(common(-40))

    assert plan.portfolio_label is ValuationLabel.UNDERPRICED
    for month in plan.months[9:]:
        assert month.amount == eur("0.00")
        assert month.sales == ()
        assert month.nothing_to_sell is NothingToSellReason.PORTFOLIO_UNDERPRICED
    assert plan.projected_year_end == eur("9000.00")


def test_e7_sale_above_the_suggestion_shrinks_later_months() -> None:
    withdrawn = (
        WithdrawnInMonth(month=9, sales=eur("9000")),
        WithdrawnInMonth(month=10, sales=eur("2000")),
    )
    plan = plan_withdrawals(common(60, withdrawn=withdrawn))

    oct_, nov, dec = plan.months[9:]
    assert oct_.kind is PlanMonthKind.CURRENT
    assert (oct_.amount, oct_.still_to_sell, oct_.withdrawn) == (
        eur("1500.00"),
        eur("0"),
        eur("2000"),
    )
    assert oct_.sales == ()
    assert oct_.nothing_to_sell is NothingToSellReason.MONTH_COVERED
    assert (nov.amount, sales_of(nov)) == (eur("750.00"), [(A, Decimal(15), eur("50.00"))])
    assert (dec.amount, sales_of(dec)) == (eur("250.00"), [(A, Decimal(5), eur("50.00"))])
    assert plan.withdrawn_so_far == eur("11000")
    assert plan.projected_year_end == eur("12000.00")


E8_WITHDRAWN = (
    WithdrawnInMonth(month=3, sales=eur("4000"), dividends=eur("600")),
    WithdrawnInMonth(month=9, sales=eur("4000"), dividends=eur("400")),
)


def test_e8a_dividends_count_toward_the_target() -> None:
    plan = plan_withdrawals(common(60, withdrawn=E8_WITHDRAWN))

    oct_, nov, dec = plan.months[9:]
    assert [m.amount for m in (oct_, nov, dec)] == [eur("1500.00"), eur("1125.00"), eur("400.00")]
    assert [sales_of(m) for m in (oct_, nov, dec)] == [
        [(A, Decimal(30), eur("50.00"))],
        [(A, Decimal(22), eur("50.00"))],
        [(A, Decimal(8), eur("50.00"))],
    ]
    assert plan.withdrawn_so_far == eur("9000")
    assert plan.projected_year_end == eur("12000.00")


def test_e8b_dividends_off_leaves_more_to_sell() -> None:
    plan = plan_withdrawals(common(60, withdrawn=E8_WITHDRAWN, dividends_count=False))

    oct_, nov, dec = plan.months[9:]
    assert (oct_.amount, sales_of(oct_)) == (eur("2000.00"), [(A, Decimal(40), eur("50.00"))])
    assert (nov.amount, sales_of(nov)) == (eur("1500.00"), [(A, Decimal(30), eur("50.00"))])
    assert (dec.amount, sales_of(dec)) == (eur("500.00"), [(A, Decimal(10), eur("50.00"))])
    assert plan.withdrawn_so_far == eur("8000")
    assert plan.projected_year_end == eur("12000.00")


def test_past_months_show_only_what_was_withdrawn() -> None:
    plan = plan_withdrawals(common(60, withdrawn=E8_WITHDRAWN))

    march = plan.months[2]
    assert march.kind is PlanMonthKind.PAST
    assert march.withdrawn == eur("4600")
    assert (march.amount, march.sales) == (None, ())
    assert plan.months[0].withdrawn == eur("0")
    assert len(plan.months) == 12


def test_e4_ordering_exhausted_holding_limit_rounding_and_underpriced_skip() -> None:
    holdings = (
        PlanHolding(C, Decimal(10), eur("400"), -50, ValuationLabel.UNDERPRICED, eur("45.00")),
        PlanHolding(B, Decimal(100), eur("4000"), 40, ValuationLabel.OVERPRICED, eur("41.999")),
        PlanHolding(A, Decimal(10), eur("600"), 60, ValuationLabel.OVERPRICED, eur("61.237")),
    )
    plan = plan_withdrawals(
        PlanInputs(
            today=date(2026, 12, 10),
            target=eur("12000"),
            withdrawn=(WithdrawnInMonth(month=11, sales=eur("11000")),),
            dividends_count=True,
            holdings=holdings,
            thresholds=LabelThresholds(),
            scaling=ValuationScaling(),
        )
    )

    assert plan.portfolio_score == 35  # 35.2 rounded half-even
    assert plan.portfolio_label is ValuationLabel.OVERPRICED
    dec = plan.months[11]
    assert dec.amount == eur("1000.00")
    assert sales_of(dec) == [(A, Decimal(10), eur("61.23")), (B, Decimal(9), eur("41.99"))]
    assert [s.amount for s in dec.sales] == [eur("612.30"), eur("377.91")]
    assert _skips(dec) == [(C, SkipReason.UNDERPRICED)]
    assert dec.planned_proceeds == eur("990.21")
    assert dec.shortfall == eur("9.79")
    assert plan.projected_year_end == eur("11990.21")
    assert plan.shortfall == eur("9.79")


def test_e5_december_shortfall_is_not_carried_into_january() -> None:
    december = plan_withdrawals(
        PlanInputs(
            today=date(2026, 12, 10),
            target=eur("12000"),
            withdrawn=(WithdrawnInMonth(month=11, sales=eur("10000")),),
            dividends_count=True,
            holdings=(etf_a(0),),
            thresholds=LabelThresholds(),
            scaling=ValuationScaling(),
        )
    )
    assert (december.months[11].amount, sales_of(december.months[11])) == (
        eur("1500.00"),
        [(A, Decimal(30), eur("50.00"))],
    )
    assert december.projected_year_end == eur("11500.00")
    assert december.shortfall == eur("500.00")

    january = plan_withdrawals(
        PlanInputs(
            today=date(2027, 1, 4),
            target=eur("12000"),
            withdrawn=(),
            dividends_count=True,
            holdings=(etf_a(0),),
            thresholds=LabelThresholds(),
            scaling=ValuationScaling(),
        )
    )
    assert january.year == 2027
    assert january.months[0].kind is PlanMonthKind.CURRENT
    assert (january.months[0].amount, sales_of(january.months[0])) == (
        eur("750.00"),
        [(A, Decimal(15), eur("50.00"))],
    )


def inputs_with(*holdings: PlanHolding, today: date = date(2026, 12, 10)) -> PlanInputs:
    """Target 12,000 with 11,000 withdrawn in the month before `today` (`R` = 1,000)."""
    return PlanInputs(
        today=today,
        target=eur("12000"),
        withdrawn=(WithdrawnInMonth(month=today.month - 1, sales=eur("11000")),),
        dividends_count=True,
        holdings=holdings,
        thresholds=LabelThresholds(),
        scaling=ValuationScaling(),
    )


def holding(
    symbol: SymbolId,
    *,
    shares: str = "100",
    value: str | None = "1000",
    score: int | None = 60,
    high_target: str | None = "10.00",
) -> PlanHolding:
    return PlanHolding(
        symbol_id=symbol,
        shares=Decimal(shares),
        value=eur(value) if value is not None else None,
        score=score,
        label=label_for(score) if score is not None else None,
        high_target=eur(high_target) if high_target is not None else None,
    )


def test_no_scored_holding_means_nothing_to_sell_for_lack_of_valuation() -> None:
    plan = plan_withdrawals(inputs_with(holding(A, score=None), holding(B, value=None)))

    assert (plan.portfolio_score, plan.portfolio_label, plan.multiplier) == (None, None, None)
    dec = plan.months[11]
    assert dec.sales == ()
    assert dec.nothing_to_sell is NothingToSellReason.NO_VALUATION
    assert plan.projected_year_end == eur("11000")


def test_weighted_score_ignores_holdings_without_score_or_value() -> None:
    plan = plan_withdrawals(
        inputs_with(
            holding(A, value="1000", score=40),
            holding(B, value=None, score=-90),
            holding(C, value="5000", score=None),
        )
    )

    assert plan.portfolio_score == 40


def test_weighted_score_rounds_half_even_before_classifying() -> None:
    # (34 + 33) / 2 = 33.5 -> 34: overpriced. (33 + 32) / 2 = 32.5 -> 32: on price.
    up = plan_withdrawals(inputs_with(holding(A, score=34), holding(B, score=33)))
    down = plan_withdrawals(inputs_with(holding(A, score=33), holding(B, score=32)))

    assert (up.portfolio_score, up.portfolio_label) == (34, ValuationLabel.OVERPRICED)
    assert (down.portfolio_score, down.portfolio_label) == (32, ValuationLabel.ON_PRICE)


def test_a_score_of_exactly_the_threshold_is_on_price() -> None:
    plan = plan_withdrawals(inputs_with(holding(A, score=33)))

    assert plan.portfolio_label is ValuationLabel.ON_PRICE
    assert plan.multiplier == Decimal("0.75")


def test_etfs_without_a_score_or_limit_price_are_skipped_with_their_reason() -> None:
    plan = plan_withdrawals(
        inputs_with(
            holding(A, score=50, high_target=None),
            holding(B, score=None),
            holding(C, score=40, high_target="0.004"),
        )
    )

    dec = plan.months[11]
    assert set(_skips(dec)) == {
        (A, SkipReason.NO_LIMIT_PRICE),
        (B, SkipReason.NO_VALUATION),
        (C, SkipReason.NO_LIMIT_PRICE),
    }
    assert dec.nothing_to_sell is NothingToSellReason.NO_ELIGIBLE_ETF


def test_fractional_shares_count_only_their_whole_shares() -> None:
    plan = plan_withdrawals(inputs_with(holding(A, shares="0.75"), holding(B, shares="2.5")))

    dec = plan.months[11]
    assert _skips(dec) == [(A, SkipReason.NO_SHARES)]
    assert sales_of(dec) == [(B, Decimal(2), eur("10.00"))]


def test_equal_scores_sell_the_larger_holding_first_then_by_symbol_id() -> None:
    plan = plan_withdrawals(
        inputs_with(
            holding(C, value="1000", high_target="400.00"),
            holding(A, value="1000", high_target="400.00"),
            holding(B, shares="1", value="2000", high_target="400.00"),
        )
    )

    assert [s.symbol_id for s in plan.months[11].sales] == [B, A]


def test_later_months_use_the_holdings_left_after_earlier_months() -> None:
    # November, R = 1,000 over 2 months at x1.5: 750 -> A's 30 shares (300), then 45 B (450).
    # December, R = 250: min(375, 250) = 250 -> A has none left, 25 B.
    plan = plan_withdrawals(
        inputs_with(holding(A, shares="30"), holding(B, score=50), today=date(2026, 11, 20))
    )

    nov, dec = plan.months[10:]
    assert sales_of(nov) == [(A, Decimal(30), eur("10.00")), (B, Decimal(45), eur("10.00"))]
    assert _skips(dec) == [(A, SkipReason.NO_SHARES)]
    assert sales_of(dec) == [(B, Decimal(25), eur("10.00"))]


def test_an_amount_below_one_share_suggests_nothing() -> None:
    plan = plan_withdrawals(inputs_with(holding(A, high_target="2000.00")))

    assert plan.months[11].nothing_to_sell is NothingToSellReason.BELOW_ONE_SHARE


def test_a_reached_target_suggests_nothing() -> None:
    inputs = PlanInputs(
        today=date(2026, 12, 10),
        target=eur("10000"),
        withdrawn=(WithdrawnInMonth(month=11, sales=eur("11000")),),
        dividends_count=True,
        holdings=(holding(A),),
        thresholds=LabelThresholds(),
        scaling=ValuationScaling(),
    )

    dec = plan_withdrawals(inputs).months[11]
    assert dec.nothing_to_sell is NothingToSellReason.TARGET_REACHED
    assert dec.amount == eur("0.00")


def test_a_reached_target_says_so_even_without_a_valuation() -> None:
    inputs = PlanInputs(
        today=date(2026, 12, 10),
        target=eur("10000"),
        withdrawn=(WithdrawnInMonth(month=11, sales=eur("11000")),),
        dividends_count=True,
        holdings=(),
        thresholds=LabelThresholds(),
        scaling=ValuationScaling(),
    )

    assert plan_withdrawals(inputs).months[11].nothing_to_sell is NothingToSellReason.TARGET_REACHED


def test_a_remainder_that_rounds_to_zero_is_not_scaled_to_zero_or_underpriced() -> None:
    inputs = PlanInputs(
        today=date(2026, 12, 10),
        target=eur("9000.01"),
        withdrawn=(WithdrawnInMonth(month=11, sales=eur("9000")),),
        dividends_count=True,
        holdings=(etf_a(0),),
        thresholds=LabelThresholds(),
        scaling=ValuationScaling(on_price=Decimal("0.4")),
    )

    dec = plan_withdrawals(inputs).months[11]
    assert dec.amount == eur("0.00")
    assert dec.nothing_to_sell is NothingToSellReason.MONTH_COVERED
