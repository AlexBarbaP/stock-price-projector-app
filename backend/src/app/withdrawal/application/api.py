"""Published application interface of the withdrawal module, and its events.

Other modules may import only this file.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import ClassVar, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.ports.events import DomainEvent
from app.withdrawal.domain.plan_snapshot import PlanSnapshot, PlanTrigger

__all__ = [
    "LimitPriceReached",
    "PlanMonthStarted",
    "PlanRecalculated",
    "PlanTrigger",
    "PlannedSale",
    "ValuationScalingSet",
    "WithdrawalApi",
    "YearlyTargetSet",
]


class WithdrawalApi(Protocol):
    """Placeholder for the withdrawal module's published interface."""


class YearlyTargetSet(DomainEvent):
    """The owner saved a Withdrawal year's Yearly target or dividends flag. No amounts.
    The withdrawal module itself recalculates the plan on it (`target-changed`)."""

    event_type: ClassVar[str] = "withdrawal.YearlyTargetSet"
    year: int


class ValuationScalingSet(DomainEvent):
    """The owner saved the Valuation scaling multipliers. No values. The withdrawal module
    itself recalculates the plan on it (`scaling-changed`)."""

    event_type: ClassVar[str] = "withdrawal.ValuationScalingSet"


class PlannedSale(BaseModel):
    """One Suggested sale of the current Plan month: whole shares at the limit price (EUR)."""

    model_config = ConfigDict(frozen=True)

    symbol_id: UUID
    shares: Decimal
    limit_price: Decimal


class PlanRecalculated(DomainEvent):
    """A recalculation stored a new Plan snapshot (never published when none is stored).
    Carries the current month's Suggested sales so spec 12 can check limit prices without a
    query. The payload is never logged."""

    event_type: ClassVar[str] = "withdrawal.PlanRecalculated"
    snapshot_id: UUID
    year: int
    plan_month: str
    """`YYYY-MM`."""
    trigger: PlanTrigger
    current_month_sales: tuple[PlannedSale, ...]

    @classmethod
    def of(cls, snapshot: PlanSnapshot, event_id: UUID) -> PlanRecalculated:
        return cls(
            event_id=event_id,
            occurred_at=snapshot.created_at,
            snapshot_id=snapshot.snapshot_id,
            year=snapshot.year,
            plan_month=snapshot.plan_month,
            trigger=snapshot.trigger,
            current_month_sales=tuple(
                PlannedSale(
                    symbol_id=s.symbol_id.value, shares=s.shares, limit_price=s.limit_price.amount
                )
                for s in snapshot.current_month_sales
            ),
        )


class PlanMonthStarted(DomainEvent):
    """The first daily recalculation of a Plan month newer than the last announced one stored
    its snapshot (spec 12, Grill Decision 13). `month_amount` is the month's amount in EUR, None
    when the plan suggests nothing to sell that month. The payload is never logged."""

    event_type: ClassVar[str] = "withdrawal.PlanMonthStarted"
    plan_month: str
    """`YYYY-MM`."""
    snapshot_id: UUID
    month_amount: Decimal | None
    job_run_id: UUID | None = None
    """The daily job run whose day announced it, for the step metrics' correlation ID."""


class LimitPriceReached(DomainEvent):
    """On the latest day of a daily run, a Suggested sale's Symbol closed at or above its limit
    price (spec 12, Grill Decision 12). Prices are in EUR. Published each such day; the
    notification's dedup key makes it one per Symbol per Plan month. The payload is never
    logged."""

    event_type: ClassVar[str] = "withdrawal.LimitPriceReached"
    symbol_id: UUID
    plan_month: str
    """`YYYY-MM`."""
    close: Decimal
    limit_price: Decimal
    price_date: date
    job_run_id: UUID | None = None
    """The daily job run whose day checked it, for the step metrics' correlation ID."""
