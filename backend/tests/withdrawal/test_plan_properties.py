"""Hypothesis properties of `plan_withdrawals` (spec 10, Testing Decisions)."""

from collections import defaultdict
from datetime import date
from decimal import ROUND_FLOOR, Decimal
from uuid import UUID

from hypothesis import given
from hypothesis import strategies as st

from app.shared_kernel.currency import Currency
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.domain.plan import (
    Plan,
    PlanHolding,
    PlanInputs,
    PlanMonthKind,
    WithdrawnInMonth,
    plan_withdrawals,
)
from app.withdrawal.domain.portfolio_label import LabelThresholds, ValuationLabel, ValuationScaling

EUR = Currency("EUR")
SYMBOLS = [SymbolId(UUID(int=i)) for i in range(1, 7)]


def money(min_value: str, max_value: str, places: int = 2) -> st.SearchStrategy[Money]:
    return st.decimals(
        min_value=Decimal(min_value), max_value=Decimal(max_value), places=places
    ).map(lambda d: Money(d, EUR))


multipliers = st.decimals(min_value=Decimal(0), max_value=Decimal(3), places=2)
scalings = st.builds(ValuationScaling, multipliers, multipliers, multipliers)
thresholds = st.builds(
    LabelThresholds,
    st.integers(min_value=-99, max_value=-1),
    st.integers(min_value=1, max_value=99),
)


@st.composite
def holdings(draw: st.DrawFn, symbol: SymbolId, limits: LabelThresholds) -> PlanHolding:
    score = draw(st.none() | st.integers(min_value=-100, max_value=100))
    return PlanHolding(
        symbol_id=symbol,
        shares=draw(st.decimals(min_value=Decimal("0.000001"), max_value=Decimal(500), places=6)),
        value=draw(st.none() | money("0", "100000")),
        score=score,
        label=limits.classify(score) if score is not None else None,
        high_target=draw(st.none() | money("0.0001", "2000", places=4)),
    )


@st.composite
def plan_inputs(draw: st.DrawFn) -> PlanInputs:
    today = draw(st.dates(min_value=date(2026, 1, 1), max_value=date(2026, 12, 31)))
    limits = draw(thresholds)
    months = draw(st.sets(st.integers(min_value=1, max_value=today.month), max_size=12))
    withdrawn = tuple(
        WithdrawnInMonth(m, draw(money("0", "5000")), draw(st.none() | money("0", "500")))
        for m in sorted(months)
    )
    symbols = draw(st.lists(st.sampled_from(SYMBOLS), unique=True, max_size=len(SYMBOLS)))
    return PlanInputs(
        today=today,
        target=draw(money("0", "60000")),
        withdrawn=withdrawn,
        dividends_count=draw(st.booleans()),
        holdings=tuple(draw(holdings(s, limits)) for s in symbols),
        thresholds=limits,
        scaling=draw(scalings),
    )


def planned_months(plan: Plan) -> list[int]:
    return [m.month for m in plan.months if m.kind is not PlanMonthKind.PAST]


@given(plan_inputs())
def test_never_more_shares_than_held_in_whole_shares(inputs: PlanInputs) -> None:
    plan = plan_withdrawals(inputs)

    planned: defaultdict[SymbolId, Decimal] = defaultdict(Decimal)
    for month in plan.months:
        for sale in month.sales:
            assert sale.shares > 0
            assert sale.shares == sale.shares.to_integral_value()
            planned[sale.symbol_id] += sale.shares
    for h in inputs.holdings:
        assert planned[h.symbol_id] <= h.shares.to_integral_value(rounding=ROUND_FLOOR)


@given(plan_inputs())
def test_planned_proceeds_stay_within_what_is_left_to_withdraw(inputs: PlanInputs) -> None:
    plan = plan_withdrawals(inputs)

    current = inputs.today.month
    counted = {w.month: w.counted(inputs.dividends_count).amount for w in inputs.withdrawn}
    before = sum((v for m, v in counted.items() if m < current), Decimal(0))
    left = max(Decimal(0), inputs.target.amount - before)
    still = max(Decimal(0), left - counted.get(current, Decimal(0)))
    proceeds = sum((m.planned_proceeds.amount for m in plan.months), Decimal(0))
    assert proceeds <= still


@given(plan_inputs())
def test_no_underpriced_etf_is_ever_suggested(inputs: PlanInputs) -> None:
    plan = plan_withdrawals(inputs)

    underpriced = {h.symbol_id for h in inputs.holdings if h.label is ValuationLabel.UNDERPRICED}
    assert not any(s.symbol_id in underpriced for m in plan.months for s in m.sales)


@given(plan_inputs())
def test_sales_follow_score_descending(inputs: PlanInputs) -> None:
    plan = plan_withdrawals(inputs)

    score = {h.symbol_id: h.score for h in inputs.holdings if h.score is not None}
    for month in plan.months:
        scores = [score[s.symbol_id] for s in month.sales]
        assert scores == sorted(scores, reverse=True)


@given(plan_inputs())
def test_the_plan_runs_from_the_current_month_to_december_and_no_further(
    inputs: PlanInputs,
) -> None:
    plan = plan_withdrawals(inputs)

    assert planned_months(plan) == list(range(inputs.today.month, 13))
    assert plan.year == inputs.today.year


@given(plan_inputs())
def test_the_plan_is_deterministic(inputs: PlanInputs) -> None:
    assert plan_withdrawals(inputs) == plan_withdrawals(inputs)
