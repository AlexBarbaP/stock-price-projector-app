"""Constructor invariants of the planning value types (spec 10, ticket 01)."""

from datetime import date
from decimal import Decimal
from uuid import UUID

import pytest

from app.shared_kernel.currency import Currency
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.domain.plan import (
    NothingToSellReason,
    PlanHolding,
    PlanInputs,
    PlanMonth,
    PlanMonthKind,
    SuggestedSale,
    WithdrawnInMonth,
)
from app.withdrawal.domain.portfolio_label import LabelThresholds, ValuationLabel, ValuationScaling

EUR, USD = Currency("EUR"), Currency("USD")
A = SymbolId(UUID("00000000-0000-7000-8000-00000000000a"))


def eur(text: str) -> Money:
    return Money(Decimal(text), EUR)


def inputs(**overrides: object) -> PlanInputs:
    fields: dict[str, object] = {
        "today": date(2026, 10, 15),
        "target": eur("12000"),
        "withdrawn": (),
        "dividends_count": True,
        "holdings": (),
        "thresholds": LabelThresholds(),
        "scaling": ValuationScaling(),
    } | overrides
    return PlanInputs(**fields)  # pyright: ignore[reportArgumentType]


@pytest.mark.parametrize(
    "multipliers",
    [
        {"overpriced": Decimal("3.01")},
        {"underpriced": Decimal("-0.1")},
        {"on_price": Decimal("0.755")},
    ],
)
def test_scaling_multipliers_are_0_to_3_with_at_most_two_decimals(
    multipliers: dict[str, Decimal],
) -> None:
    with pytest.raises(InvalidValueError):
        ValuationScaling(**multipliers)


def test_scaling_accepts_the_edges() -> None:
    scaling = ValuationScaling(overpriced=Decimal("3.00"), on_price=Decimal("0.01"))
    assert scaling.multiplier(ValuationLabel.OVERPRICED) == Decimal(3)


def test_thresholds_need_lower_below_zero_below_upper() -> None:
    with pytest.raises(InvalidValueError):
        LabelThresholds(lower=10, upper=33)


@pytest.mark.parametrize(
    "overrides",
    [
        {"target": eur("-1")},
        {"target": Money(Decimal(100), USD)},
        {"withdrawn": (WithdrawnInMonth(11, eur("1")),)},
        {"withdrawn": (WithdrawnInMonth(3, eur("1")), WithdrawnInMonth(3, eur("2")))},
        {"withdrawn": (WithdrawnInMonth(3, Money(Decimal(1), USD)),)},
        {"holdings": (PlanHolding(A, Decimal(1), None, None, None, Money(Decimal(10), USD)),)},
        {
            "holdings": (
                PlanHolding(A, Decimal(1), None, None, None, None),
                PlanHolding(A, Decimal(2), None, None, None, None),
            )
        },
    ],
)
def test_plan_inputs_reject_inconsistent_values(overrides: dict[str, object]) -> None:
    with pytest.raises(InvalidValueError):
        inputs(**overrides)


@pytest.mark.parametrize(
    ("shares", "score", "label", "high_target"),
    [
        (Decimal(0), None, None, None),
        (Decimal(1), 10, None, None),
        (Decimal(1), 101, ValuationLabel.OVERPRICED, None),
        (Decimal(1), None, None, eur("0")),
    ],
)
def test_a_plan_holding_checks_its_values(
    shares: Decimal, score: int | None, label: ValuationLabel | None, high_target: Money | None
) -> None:
    with pytest.raises(InvalidValueError):
        PlanHolding(A, shares, None, score, label, high_target)


@pytest.mark.parametrize(("shares", "limit"), [("1.5", "10.00"), ("0", "10.00"), ("1", "10.001")])
def test_a_suggested_sale_is_whole_shares_at_a_cent_limit(shares: str, limit: str) -> None:
    with pytest.raises(InvalidValueError):
        SuggestedSale(A, Decimal(shares), eur(limit))


def test_a_past_month_carries_no_suggestion() -> None:
    with pytest.raises(InvalidValueError):
        PlanMonth(3, PlanMonthKind.PAST, eur("0"), amount=eur("10"), still_to_sell=eur("10"))


def test_a_planned_month_without_a_sale_says_why() -> None:
    with pytest.raises(InvalidValueError):
        PlanMonth(11, PlanMonthKind.FUTURE, eur("0"), amount=eur("10"), still_to_sell=eur("10"))
    month = PlanMonth(
        11,
        PlanMonthKind.FUTURE,
        eur("0"),
        amount=eur("10"),
        still_to_sell=eur("10"),
        nothing_to_sell=NothingToSellReason.BELOW_ONE_SHARE,
    )
    assert month.shortfall == eur("10")


def test_planned_proceeds_never_exceed_what_is_still_to_sell() -> None:
    with pytest.raises(InvalidValueError):
        PlanMonth(
            11,
            PlanMonthKind.FUTURE,
            eur("0"),
            amount=eur("10"),
            still_to_sell=eur("10"),
            sales=(SuggestedSale(A, Decimal(2), eur("6.00")),),
        )
