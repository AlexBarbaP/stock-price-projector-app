"""The Plan aggregate as stored: one snapshot per recalculation (spec 10, Grill Decision 5)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.domain.plan import Plan, SuggestedSale

_SATURDAY = 5


def _last_trading_day_before(day: date) -> date:
    """The latest weekday before `day` (public holidays are not modelled)."""
    previous = day - timedelta(days=1)
    while previous.weekday() >= _SATURDAY:
        previous -= timedelta(days=1)
    return previous


def prices_stale(prices_day: date, today: date) -> bool:
    """Stale plan prices: the Plan prices as of (its Amsterdam date) is before the last Trading
    day before today, so at least one Trading day's close is missing."""
    return prices_day < _last_trading_day_before(today)


class PlanTrigger(StrEnum):
    """What made a recalculation run; each snapshot records it for the history timeline."""

    SALE_RECORDED = "sale-recorded"
    TRANSACTIONS_CHANGED = "transactions-changed"
    TARGET_CHANGED = "target-changed"
    SCALING_CHANGED = "scaling-changed"
    VALUATION_SETTINGS_CHANGED = "valuation-settings-changed"
    DAILY = "daily"
    """The daily recalculation of a trading day (spec 12); settled over spec 10's draft
    `prices-updated`, since a catch-up recalculates each trading day."""
    FIRST_VIEW = "first-view"
    """The plan was asked for and no snapshot exists for the current plan month yet (none for
    the year, or the latest is from an earlier month)."""


@dataclass(frozen=True, slots=True)
class TriggeringSale:
    """The sale a `sale-recorded` snapshot was made for, as the owner entered it: shares and
    the price per share in euro."""

    symbol_id: SymbolId
    shares: Decimal
    price: Money

    def __post_init__(self) -> None:
        if not self.shares.is_finite() or self.shares <= 0:
            raise InvalidValueError("a Triggering sale has shares > 0")
        if self.price.amount <= 0:
            raise InvalidValueError("a Triggering sale has a price > 0")


@dataclass(frozen=True, slots=True)
class PlanSnapshot:
    """A stored Plan with when and why it was made and the fingerprint of its inputs.

    Snapshots are never changed, except that equal inputs at newer prices move the Plan prices
    as of forward (`with_prices_confirmed`); a recalculation whose inputs fingerprint equals the
    year's latest snapshot's stores none.
    """

    snapshot_id: UUID
    created_at: datetime
    trigger: PlanTrigger
    inputs_fingerprint: str
    plan: Plan
    prices_as_of: datetime | None = None
    """Plan prices as of: the oldest Latest price among the held ETFs when the plan was made;
    None when none had a price or the snapshot was stored before spec 14."""
    sale: TriggeringSale | None = None
    """The Triggering sale of a `sale-recorded` snapshot; None for any other trigger and for a
    snapshot stored before spec 14."""

    def __post_init__(self) -> None:
        if self.created_at.utcoffset() is None:
            raise InvalidValueError("a snapshot's created_at is timezone-aware")
        if not self.inputs_fingerprint:
            raise InvalidValueError("a snapshot has an inputs fingerprint")
        if self.prices_as_of is not None and self.prices_as_of.utcoffset() is None:
            raise InvalidValueError("a snapshot's prices_as_of is timezone-aware")
        if self.sale is not None and self.trigger is not PlanTrigger.SALE_RECORDED:
            raise InvalidValueError("only a sale-recorded snapshot has a Triggering sale")

    def with_prices_confirmed(self, as_of: datetime) -> PlanSnapshot | None:
        """This snapshot with its Plan prices as of moved to `as_of`, when newer prices left the
        plan unchanged (ADR 0052). None when `as_of` is not later than the current one: it never
        moves backwards. A snapshot without a Plan prices as of takes any `as_of`."""
        if as_of.utcoffset() is None:
            raise InvalidValueError("a snapshot's prices_as_of is timezone-aware")
        if self.prices_as_of is not None and as_of <= self.prices_as_of:
            return None
        return replace(self, prices_as_of=as_of)

    @property
    def year(self) -> int:
        return self.plan.year

    @property
    def plan_month(self) -> str:
        """The current month when the plan was made, `YYYY-MM`."""
        return f"{self.plan.today:%Y-%m}"

    @property
    def current_month_sales(self) -> tuple[SuggestedSale, ...]:
        return self.plan.months[self.plan.today.month - 1].sales
