"""`RecordSale`'s stored-plan fallback: a failure there never turns a sale into an error."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from app.platform.clock import FixedClock
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.application.get_current_plan import PlanStatus
from app.withdrawal.application.ports.outbound.sale_recorder import SaleToRecord
from app.withdrawal.application.record_sale import RecordSale
from tests.withdrawal.fakes import A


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
