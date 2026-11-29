"""Use case: record a sale through the portfolio, then recalculate the plan and return it.

`withdrawal` never writes the portfolio. The portfolio commits the sell in its own unit of work;
everything after it is best-effort in a savepoint, so a failure never answers an error for a
sale that is already recorded. The per-year lock in `RecalculatePlan` and the inputs fingerprint
let the recalculation here and the later `TransactionRecorded` delivery store one snapshot.
Whichever of the two takes the lock first stores it, so the snapshot's trigger is
`sale-recorded` or, when the dispatcher wins that race, `transactions-changed`; the plan is the
same either way (decision: documented, not forced)."""

from dataclasses import dataclass

import structlog

from app.shared_kernel.clock import Clock
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_price, round_quantity
from app.withdrawal.application.get_current_plan import CurrentPlan, GetCurrentPlan, PlanStatus
from app.withdrawal.application.owner_today import owner_today
from app.withdrawal.application.ports.outbound.best_effort import BestEffortScope
from app.withdrawal.application.ports.outbound.plan_snapshots import PlanSnapshotReader
from app.withdrawal.application.ports.outbound.repositories import WithdrawalYearReader
from app.withdrawal.application.ports.outbound.sale_recorder import SaleRecorder, SaleToRecord
from app.withdrawal.application.recalculate_plan import RecalculatePlan
from app.withdrawal.domain.plan import EUR
from app.withdrawal.domain.plan_snapshot import PlanSnapshot, PlanTrigger, TriggeringSale

log = structlog.get_logger("withdrawal")


@dataclass(frozen=True, slots=True)
class RecordedSale:
    plan: CurrentPlan
    plan_pending: bool
    """True when the sale is recorded but the plan could not be recalculated; `plan` is then the
    latest stored one."""


def _triggering_sale(sale: SaleToRecord) -> TriggeringSale | None:
    """The sale rounded as it is stored (ADR 0004: price 4 dp, shares 6 dp); None when either
    rounds to 0, so no snapshot is stored that no read could load."""
    shares, price = round_quantity(sale.quantity), round_price(sale.price)
    if shares <= 0 or price <= 0:
        return None
    return TriggeringSale(sale.symbol_id, shares, Money(price, EUR))


class RecordSale:
    def __init__(
        self,
        sales: SaleRecorder,
        recalculate: RecalculatePlan,
        current_plan: GetCurrentPlan,
        snapshots: PlanSnapshotReader,
        years: WithdrawalYearReader,
        clock: Clock,
        best_effort: BestEffortScope,
    ) -> None:
        self._sales = sales
        self._recalculate = recalculate
        self._current_plan = current_plan
        self._snapshots = snapshots
        self._years = years
        self._clock = clock
        self._best_effort = best_effort

    async def __call__(self, sale: SaleToRecord) -> RecordedSale:
        await self._sales.record(sale)
        try:
            async with self._best_effort.scope():
                await self._recalculate.execute(
                    PlanTrigger.SALE_RECORDED,
                    sale=_triggering_sale(sale),
                )
                return RecordedSale(await self._current_plan(), plan_pending=False)
        except Exception as e:
            # The error type only: its message may carry values.
            log.warning("sale_plan_recalculation_failed", error_type=type(e).__name__)
        return RecordedSale(await self._stored_plan(), plan_pending=True)

    async def _stored_plan(self) -> CurrentPlan:
        """The latest stored plan. Never raises and never claims `no-target` while a target may
        exist: with a target but no stored plan the status is `ok` and the snapshot is None."""
        year = owner_today(self._clock).year
        try:
            async with self._best_effort.scope():
                if await self._years.get(year) is None:
                    return CurrentPlan(year, PlanStatus.NO_TARGET, None)
                snapshot = await self._snapshots.latest(year)
                if snapshot is None:
                    return CurrentPlan(year, PlanStatus.OK, None)
                return await self._with_extras(snapshot)
        except Exception as e:
            log.warning("sale_stored_plan_failed", error_type=type(e).__name__)
            return CurrentPlan(year, PlanStatus.OK, None)

    async def _with_extras(self, snapshot: PlanSnapshot) -> CurrentPlan:
        """The stored snapshot with the year's Recorded sales and its staleness; the bare
        snapshot when those reads fail, so the fallback never fails after a recorded sale."""
        try:
            async with self._best_effort.scope():
                return await self._current_plan.of(snapshot)
        except Exception as e:
            log.warning("sale_stored_plan_extras_failed", error_type=type(e).__name__)
            return CurrentPlan(snapshot.year, PlanStatus.OK, snapshot)
