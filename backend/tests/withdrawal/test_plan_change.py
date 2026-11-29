"""The pure Plan change (spec 14): what a Plan snapshot changed against the year's previous one.
The HTTP tests cover the worked E3 changes; these cover what E3 cannot reach."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

import pytest

from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.domain.plan import EUR, Plan, PlanMonth, PlanMonthKind, SuggestedSale
from app.withdrawal.domain.plan_change import ShareChange, plan_change
from app.withdrawal.domain.plan_snapshot import PlanSnapshot, PlanTrigger, TriggeringSale

A = SymbolId(UUID("00000000-0000-7000-8000-00000000000a"))
B = SymbolId(UUID("00000000-0000-7000-8000-00000000000b"))
TODAY = date(2026, 11, 2)
LIMIT = Money(Decimal(50), EUR)


def _month(month: int, sales: dict[SymbolId, int]) -> PlanMonth:
    kind = (
        PlanMonthKind.PAST
        if month < TODAY.month
        else PlanMonthKind.CURRENT
        if month == TODAY.month
        else PlanMonthKind.FUTURE
    )
    if kind is PlanMonthKind.PAST:
        return PlanMonth(month, kind, Money.zero(EUR))
    planned = tuple(SuggestedSale(s, Decimal(n), LIMIT) for s, n in sales.items())
    amount = Money(Decimal(50 * sum(sales.values())), EUR)
    return PlanMonth(month, kind, Money.zero(EUR), amount, amount, planned)


def _snapshot(
    november: dict[SymbolId, int],
    december: dict[SymbolId, int],
    *,
    sale: TriggeringSale | None = None,
) -> PlanSnapshot:
    by_month = {11: november, 12: december}
    plan = Plan(
        today=TODAY,
        target=Money(Decimal(12000), EUR),
        portfolio_score=None,
        portfolio_label=None,
        multiplier=None,
        months=tuple(_month(m, by_month.get(m, {})) for m in range(1, 13)),
    )
    trigger = PlanTrigger.SALE_RECORDED if sale else PlanTrigger.TRANSACTIONS_CHANGED
    return PlanSnapshot(
        UUID(int=1), datetime(2026, 11, 2, tzinfo=UTC), trigger, "f", plan, sale=sale
    )


def test_an_etf_no_longer_sold_shows_zero_shares_after_the_ones_still_sold() -> None:
    before = _snapshot({A: 10}, {A: 4, B: 3})
    after = _snapshot({A: 10}, {B: 5})

    change = plan_change(after, before)

    assert change.share_changes == (
        ShareChange(12, B, Decimal(3), Decimal(5)),
        ShareChange(12, A, Decimal(4), Decimal(0)),
    )
    assert change.suggestion_unchanged is True


def test_a_new_etf_in_the_current_month_changes_the_suggestion() -> None:
    change = plan_change(_snapshot({A: 10, B: 1}, {A: 2}), _snapshot({A: 10}, {A: 2}))

    assert change.share_changes == (ShareChange(11, B, Decimal(0), Decimal(1)),)
    assert change.suggestion_unchanged is False


def test_only_a_sale_recorded_snapshot_carries_a_triggering_sale() -> None:
    sale = TriggeringSale(A, Decimal(3), Money(Decimal("98.55"), EUR))
    snapshot = _snapshot({A: 7}, {A: 2}, sale=sale)

    assert plan_change(snapshot, None).sale == sale
    with pytest.raises(InvalidValueError):
        PlanSnapshot(
            UUID(int=2), snapshot.created_at, PlanTrigger.DAILY, "f", snapshot.plan, sale=sale
        )
