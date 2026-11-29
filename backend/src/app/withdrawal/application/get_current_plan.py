"""Query: the current Withdrawal year's latest Plan snapshot, computed and stored when the year
has none for the current plan month yet, or `no-target` while the year has no Yearly target.
With a plan it also reads the year's Recorded sales from `portfolio` (one batch call) and says
whether the plan's prices are stale."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal
from enum import StrEnum

from app.shared_kernel.clock import Clock
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.money import Money
from app.withdrawal.application.owner_today import OWNER_ZONE, owner_today
from app.withdrawal.application.ports.outbound.plan_snapshots import PlanSnapshotReader
from app.withdrawal.application.ports.outbound.portfolio_reader import (
    PortfolioReader,
    RecordedSaleView,
)
from app.withdrawal.application.ports.outbound.repositories import WithdrawalYearReader
from app.withdrawal.application.recalculate_plan import RecalculatePlan
from app.withdrawal.domain.plan import Plan
from app.withdrawal.domain.plan_snapshot import PlanSnapshot, PlanTrigger, prices_stale

_PROGRESS_STEP = Decimal("0.0001")


def progress_of(withdrawn: Money, target: Money) -> Decimal | None:
    """The share of the target already withdrawn, for the progress bar (0 to 1, 4 dp)."""
    if target.amount <= 0:
        return None
    ratio = min(max(withdrawn.amount, Decimal(0)) / target.amount, Decimal(1))
    return ratio.quantize(_PROGRESS_STEP, rounding=ROUND_HALF_EVEN)


class PlanStatus(StrEnum):
    OK = "ok"
    NO_TARGET = "no-target"


@dataclass(frozen=True, slots=True)
class CurrentPlan:
    year: int
    status: PlanStatus
    snapshot: PlanSnapshot | None
    """None when the status is `no-target`; also None with `ok` only for a sale recorded while
    no plan could be stored yet (`plan_pending`)."""
    recorded_sales: tuple[RecordedSaleView, ...] = ()
    """The Withdrawal year's Recorded sales by trade date (empty when they were not read)."""
    prices_stale: bool | None = None
    """Whether the plan's prices are stale today; None without a Plan prices as of."""

    @property
    def progress(self) -> Decimal | None:
        """Withdrawn so far / target; None without a plan or with a target of 0."""
        return self._share_of_target(lambda plan: plan.withdrawn_so_far)

    @property
    def planned_progress(self) -> Decimal | None:
        """Still planned / target, like `progress`."""
        return self._share_of_target(lambda plan: plan.still_planned)

    @property
    def projected_progress(self) -> Decimal | None:
        """Projected year-end total / target, like `progress`."""
        return self._share_of_target(lambda plan: plan.projected_year_end)

    def _share_of_target(self, amount: Callable[[Plan], Money]) -> Decimal | None:
        if self.snapshot is None:
            return None
        return progress_of(amount(self.snapshot.plan), self.snapshot.plan.target)

    def recorded_in(self, month: int) -> tuple[RecordedSaleView, ...]:
        return tuple(s for s in self.recorded_sales if s.trade_date.month == month)


class GetCurrentPlan:
    def __init__(
        self,
        years: WithdrawalYearReader,
        snapshots: PlanSnapshotReader,
        recalculate: RecalculatePlan,
        portfolio: PortfolioReader,
        clock: Clock,
    ) -> None:
        self._years = years
        self._snapshots = snapshots
        self._recalculate = recalculate
        self._portfolio = portfolio
        self._clock = clock

    async def __call__(self) -> CurrentPlan:
        today = owner_today(self._clock)
        year = today.year
        if await self._years.get(year) is None:
            return CurrentPlan(year, PlanStatus.NO_TARGET, None)
        snapshot = await self._snapshots.latest(year)
        if snapshot is None or snapshot.plan_month != f"{today:%Y-%m}":
            # None yet, or made in an earlier month: never serve last month as the current one.
            await self._recalculate.execute(PlanTrigger.FIRST_VIEW)
            snapshot = await self._snapshots.latest(year)
        if snapshot is None:  # pragma: no cover - a year with a target always gets one
            return CurrentPlan(year, PlanStatus.NO_TARGET, None)
        return await self._of(snapshot)

    async def _of(self, snapshot: PlanSnapshot) -> CurrentPlan:
        """A stored snapshot with the year's Recorded sales and its prices' staleness today."""
        today = owner_today(self._clock)
        year = snapshot.year
        sales = await self._portfolio.recorded_sales(
            DateRange(date(year, 1, 1), date(year, 12, 31))
        )
        return CurrentPlan(
            year,
            PlanStatus.OK,
            snapshot,
            recorded_sales=_by_trade_date(sales),
            prices_stale=None
            if snapshot.prices_as_of is None
            else prices_stale(snapshot.prices_as_of.astimezone(OWNER_ZONE).date(), today),
        )


def _by_trade_date(sales: Sequence[RecordedSaleView]) -> tuple[RecordedSaleView, ...]:
    return tuple(sorted(sales, key=lambda s: s.trade_date))
