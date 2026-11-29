"""Plan change: what a Plan snapshot changed against the Withdrawal year's previous one, for the
plan history (spec 14). Pure: both snapshots come in, the change comes out."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.domain.plan import DECEMBER, PlanMonth, SuggestedSale
from app.withdrawal.domain.plan_snapshot import PlanSnapshot, TriggeringSale
from app.withdrawal.domain.portfolio_label import ValuationLabel

_NONE = Decimal(0)


@dataclass(frozen=True, slots=True)
class ShareChange:
    """A Symbol and Plan month whose suggested shares differ from the previous snapshot's (0
    for no sale)."""

    month: int
    symbol_id: SymbolId
    previous_shares: Decimal
    shares: Decimal


@dataclass(frozen=True, slots=True)
class PlanChange:
    """The previous fields are None for the year's first snapshot."""

    sale: TriggeringSale | None
    previous_target: Money | None
    previous_portfolio_label: ValuationLabel | None
    previous_multiplier: Decimal | None
    current_month_sales: tuple[SuggestedSale, ...]
    """The current month's Suggested sales: their limit prices."""
    still_to_sell: Money | None
    """What the current month still has to sell."""
    share_changes: tuple[ShareChange, ...]
    suggestion_unchanged: bool
    """The current month suggests the same ETFs with the same shares as the previous snapshot;
    False without one."""


def _shares(month: PlanMonth) -> dict[SymbolId, Decimal]:
    return {s.symbol_id: s.shares for s in month.sales}


def _changes_in(month: int, now: PlanMonth, before: PlanMonth) -> Iterable[ShareChange]:
    current, previous = _shares(now), _shares(before)
    # This snapshot's sale order, then the ETFs it no longer sells in the previous one's.
    symbols = [*current, *(s for s in previous if s not in current)]
    for symbol in symbols:
        old, new = previous.get(symbol, _NONE), current.get(symbol, _NONE)
        if old != new:
            yield ShareChange(month, symbol, old, new)


def plan_change(snapshot: PlanSnapshot, previous: PlanSnapshot | None) -> PlanChange:
    """`previous` is the year's snapshot made just before `snapshot`, or None."""
    plan = snapshot.plan
    first_month = plan.today.month
    current = plan.months[first_month - 1]
    if previous is None:
        return PlanChange(
            sale=snapshot.sale,
            previous_target=None,
            previous_portfolio_label=None,
            previous_multiplier=None,
            current_month_sales=current.sales,
            still_to_sell=current.still_to_sell,
            share_changes=(),
            suggestion_unchanged=False,
        )
    before = previous.plan
    changes = tuple(
        change
        for month in range(first_month, DECEMBER + 1)
        for change in _changes_in(month, plan.months[month - 1], before.months[month - 1])
    )
    return PlanChange(
        sale=snapshot.sale,
        previous_target=before.target,
        previous_portfolio_label=before.portfolio_label,
        previous_multiplier=before.multiplier,
        current_month_sales=current.sales,
        still_to_sell=current.still_to_sell,
        share_changes=changes,
        suggestion_unchanged=_shares(current) == _shares(before.months[first_month - 1]),
    )
