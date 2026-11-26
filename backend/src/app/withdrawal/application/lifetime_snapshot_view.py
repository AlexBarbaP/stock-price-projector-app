"""Result type of the Lifetime snapshots query: a stored row as read, not the aggregate."""

from dataclasses import dataclass
from datetime import datetime

from app.shared_kernel.money import Money
from app.withdrawal.domain.longevity import ProjectedLifetime


@dataclass(frozen=True, slots=True)
class LifetimeSnapshotView:
    year: int
    target: Money
    median: ProjectedLifetime
    pessimistic: ProjectedLifetime
    horizon_months: int
    computed_at: datetime
