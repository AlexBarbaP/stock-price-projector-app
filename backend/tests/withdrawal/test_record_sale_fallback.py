"""`RecordSale`'s stored-plan fallback: a failure there never turns a sale into an error."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import uuid4

from app.platform.clock import FixedClock
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.application.get_current_plan import CurrentPlan, PlanStatus
from app.withdrawal.application.ports.outbound.portfolio_reader import RecordedSaleView
from app.withdrawal.application.ports.outbound.sale_recorder import SaleToRecord
from app.withdrawal.application.record_sale import RecordSale
from app.withdrawal.domain.plan_snapshot import PlanSnapshot
from tests.withdrawal.fakes import A
from tests.withdrawal.test_plan_change import _snapshot  # pyright: ignore[reportPrivateUsage]


class _Sales:
    def __init__(self) -> None:
        self.recorded: list[SaleToRecord] = []

    async def record(self, sale: SaleToRecord) -> None:
        self.recorded.append(sale)


class _Failing:
    """Every call raises, whatever it is asked."""

    def __getattr__(self, name: str) -> Any:
        async def fail(*args: object, **kwargs: object) -> Any:
            raise RuntimeError("database gone")

        return fail

    async def execute(self, *args: object) -> None:
        raise RuntimeError("database gone")

    async def __call__(self) -> None:
        raise RuntimeError("database gone")


class _Scope:
    @asynccontextmanager
    async def scope(self) -> AsyncGenerator[None]:
        yield


async def test_when_even_the_stored_plan_cannot_be_read_the_sale_still_answers_pending() -> None:
    sales = _Sales()
    failing: Any = _Failing()
    use_case = RecordSale(
        sales,
        failing,
        failing,
        failing,
        failing,
        FixedClock(datetime(2026, 11, 26, 12, tzinfo=UTC)),
        _Scope(),
    )

    recorded = await use_case(
        SaleToRecord(SymbolId(A.value), date(2026, 11, 20), Decimal(1), Decimal(10), Decimal(0))
    )

    assert len(sales.recorded) == 1
    assert recorded.plan_pending is True
    assert recorded.plan.status is PlanStatus.OK  # never no-target while the target is unknown
    assert recorded.plan.snapshot is None


class _Years:
    async def get(self, year: int) -> object:
        return object()


class _Snapshots:
    def __init__(self, snapshot: PlanSnapshot) -> None:
        self._snapshot = snapshot

    async def latest(self, year: int) -> PlanSnapshot:
        return self._snapshot


_RECORDED = RecordedSaleView(
    uuid4(), date(2026, 11, 2), SymbolId(A.value), Decimal(1), Decimal(10), Decimal(10)
)


class _CurrentPlan:
    """`of` adds the Recorded sales and prices_stale to a stored snapshot, or fails."""

    def __init__(self, *, fails: bool = False) -> None:
        self._fails = fails

    async def of(self, snapshot: PlanSnapshot) -> CurrentPlan:
        if self._fails:
            raise RuntimeError("portfolio gone")
        return CurrentPlan(
            snapshot.year, PlanStatus.OK, snapshot, recorded_sales=(_RECORDED,), prices_stale=True
        )


def _pending(current: _CurrentPlan, snapshot: PlanSnapshot) -> RecordSale:
    failing: Any = _Failing()
    return RecordSale(
        _Sales(),
        failing,
        current,  # pyright: ignore[reportArgumentType]
        _Snapshots(snapshot),  # pyright: ignore[reportArgumentType]
        _Years(),  # pyright: ignore[reportArgumentType]
        FixedClock(datetime(2026, 11, 2, 12, tzinfo=UTC)),
        _Scope(),
    )


_SALE = SaleToRecord(SymbolId(A.value), date(2026, 11, 2), Decimal(1), Decimal(10), Decimal(0))


async def test_a_pending_sale_answers_the_stored_plan_with_its_staleness() -> None:
    snapshot = _snapshot({A: 1}, {A: 1})

    recorded = await _pending(_CurrentPlan(), snapshot)(_SALE)

    assert recorded.plan_pending is True
    assert recorded.plan.snapshot == snapshot
    assert recorded.plan.prices_stale is True
    assert recorded.plan.recorded_sales == (_RECORDED,)


async def test_a_pending_sale_falls_back_to_the_bare_snapshot_when_the_extras_fail() -> None:
    snapshot = _snapshot({A: 1}, {A: 1})

    recorded = await _pending(_CurrentPlan(fails=True), snapshot)(_SALE)

    assert recorded.plan_pending is True
    assert recorded.plan.snapshot == snapshot
    assert recorded.plan.prices_stale is None
