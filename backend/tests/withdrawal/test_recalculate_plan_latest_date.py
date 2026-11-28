"""The plan recalculation reads the latest plan date only when `not_before_latest` applies."""

from datetime import UTC, date, datetime
from typing import Any, cast

from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from app.withdrawal.application.recalculate_plan import RecalculatePlan
from app.withdrawal.domain.plan_snapshot import PlanTrigger

LATEST = date(2026, 12, 3)
EARLIER = date(2026, 12, 2)


class _Snapshots:
    def __init__(self, latest: date | None) -> None:
        self.latest = latest
        self.latest_reads = 0

    async def lock_year(self, year: int) -> None:
        return None

    async def latest_plan_date(self, year: int) -> date | None:
        self.latest_reads += 1
        return self.latest


class _Years:
    """No withdrawal year: a run that gets past the late-event rule stops here, observably."""

    def __init__(self) -> None:
        self.reads = 0

    async def get(self, year: int) -> None:
        self.reads += 1


def _use_case(snapshots: _Snapshots, years: _Years) -> RecalculatePlan:
    return RecalculatePlan(
        cast(Any, years),
        cast(Any, None),
        cast(Any, None),
        cast(Any, None),
        cast(Any, snapshots),
        cast(Any, None),
        FixedClock(datetime(2026, 12, 4, 12, 0, tzinfo=UTC)),
        SequentialIdGenerator(),
    )


async def test_the_latest_plan_date_is_not_read_without_the_rule():
    snapshots, years = _Snapshots(LATEST), _Years()
    await _use_case(snapshots, years).execute(PlanTrigger.DAILY, day=EARLIER)
    assert snapshots.latest_reads == 0
    assert years.reads == 1


async def test_a_late_catch_up_day_before_a_newer_snapshot_still_skips():
    snapshots, years = _Snapshots(LATEST), _Years()
    result = await _use_case(snapshots, years).execute(
        PlanTrigger.DAILY, day=EARLIER, not_before_latest=True
    )
    assert result is None
    assert snapshots.latest_reads == 1
    assert years.reads == 0


async def test_a_day_not_before_the_latest_goes_on_with_the_rule():
    snapshots, years = _Snapshots(EARLIER), _Years()
    await _use_case(snapshots, years).execute(PlanTrigger.DAILY, day=LATEST, not_before_latest=True)
    assert snapshots.latest_reads == 1
    assert years.reads == 1
