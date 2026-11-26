"""Use case: record a sale through the portfolio, then recalculate the plan and return it.

`withdrawal` never writes the portfolio. The portfolio commits the sell in its own unit of work;
everything after it is best-effort in a savepoint, so a failure never answers an error for a
sale that is already recorded. The per-year lock in `RecalculatePlan` and the inputs fingerprint
let the recalculation here and the later `TransactionRecorded` delivery store one snapshot."""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Any

import structlog

from app.shared_kernel.clock import Clock
from app.withdrawal.application.get_current_plan import CurrentPlan, GetCurrentPlan, PlanStatus
from app.withdrawal.application.ports.outbound.plan_snapshots import PlanSnapshotReader
from app.withdrawal.application.ports.outbound.sale_recorder import SaleRecorder, SaleToRecord
from app.withdrawal.application.recalculate_plan import RecalculatePlan, owner_today
from app.withdrawal.domain.plan_snapshot import PlanTrigger

log = structlog.get_logger("withdrawal")


@dataclass(frozen=True, slots=True)
class RecordedSale:
    plan: CurrentPlan
    plan_pending: bool
    """True when the sale is recorded but the plan could not be recalculated; `plan` is then the
    latest stored one."""


class RecordSale:
    def __init__(
        self,
        sales: SaleRecorder,
        recalculate: RecalculatePlan,
        current_plan: GetCurrentPlan,
        snapshots: PlanSnapshotReader,
        clock: Clock,
        savepoint: Callable[[], AbstractAsyncContextManager[Any]],
    ) -> None:
        self._sales = sales
        self._recalculate = recalculate
        self._current_plan = current_plan
        self._snapshots = snapshots
        self._clock = clock
        self._savepoint = savepoint

    async def __call__(self, sale: SaleToRecord) -> RecordedSale:
        await self._sales.record(sale)
        try:
            async with self._savepoint():
                await self._recalculate.execute(PlanTrigger.SALE_RECORDED)
                return RecordedSale(await self._current_plan(), plan_pending=False)
        except Exception as e:
            # The error type only: its message may carry values.
            log.warning("sale_plan_recalculation_failed", error_type=type(e).__name__)
        return RecordedSale(await self._stored_plan(), plan_pending=True)

    async def _stored_plan(self) -> CurrentPlan:
        year = owner_today(self._clock).year
        snapshot = await self._snapshots.latest(year)
        if snapshot is None:
            return CurrentPlan(year, PlanStatus.NO_TARGET, None)
        return CurrentPlan(year, PlanStatus.OK, snapshot)
