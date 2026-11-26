"""The Plan aggregate as stored: one snapshot per recalculation (spec 10, Grill Decision 5)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from app.shared_kernel.errors import InvalidValueError
from app.withdrawal.domain.plan import Plan, SuggestedSale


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
class PlanSnapshot:
    """A stored Plan with when and why it was made and the fingerprint of its inputs.

    Snapshots are never changed; a recalculation whose inputs fingerprint equals the year's
    latest snapshot's stores none.
    """

    snapshot_id: UUID
    created_at: datetime
    trigger: PlanTrigger
    inputs_fingerprint: str
    plan: Plan

    def __post_init__(self) -> None:
        if self.created_at.utcoffset() is None:
            raise InvalidValueError("a snapshot's created_at is timezone-aware")
        if not self.inputs_fingerprint:
            raise InvalidValueError("a snapshot has an inputs fingerprint")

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
