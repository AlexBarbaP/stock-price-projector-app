"""`SqlNotificationRepository` and `SqlNotificationsApi` under concurrency (Postgres container)."""

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from app.notifications.adapters.inbound.api import SqlNotificationsApi
from app.notifications.adapters.outbound.notifications import SqlNotificationRepository
from app.platform.clock import FixedClock
from app.platform.database import create_session_factory
from app.platform.ids import Uuid7Generator

AT = datetime(2026, 11, 24, 10, 0, tzinfo=UTC)
FP = "fingerprint-1"


@pytest.fixture
async def engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(text("TRUNCATE notifications.notification"))
    yield eng
    await eng.dispose()


def _api(engine: AsyncEngine, now: datetime = AT) -> SqlNotificationsApi:
    return SqlNotificationsApi(create_session_factory(engine), FixedClock(now), Uuid7Generator())


async def _rows(engine: AsyncEngine) -> list[Any]:
    async with engine.connect() as conn:
        result = await conn.execute(
            text("SELECT id, read_at, occurrences FROM notifications.notification")
        )
        return list(result)


async def _insert_read(engine: AsyncEngine, read_at: datetime) -> UUID:
    new_id = Uuid7Generator().new_id()
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO notifications.notification (id, kind, severity, title, message,"
                " created_at, read_at, fingerprint, occurrences) VALUES (:id, 'unexpected_error',"
                " 'error', 't', 'm', :created, :read_at, :fp, 1)"
            ),
            {"id": new_id, "created": AT - timedelta(minutes=5), "read_at": read_at, "fp": FP},
        )
    return new_id


async def test_concurrent_first_reports_of_one_fingerprint_make_one_notification(
    engine: AsyncEngine,
):
    api = _api(engine)

    await asyncio.gather(*(api.report_unhandled_error(FP, "GET /x", f"ref-{i}") for i in range(8)))

    [row] = await _rows(engine)
    assert row.occurrences == 8


async def test_concurrent_reports_each_count(engine: AsyncEngine):
    api = _api(engine)
    await api.report_unhandled_error(FP, "GET /x", "ref-0")

    await asyncio.gather(*(api.report_unhandled_error(FP, "GET /x", f"ref-{i}") for i in range(5)))

    [row] = await _rows(engine)
    assert row.occurrences == 6


async def test_a_report_against_a_read_notification_keeps_its_read_time(engine: AsyncEngine):
    read_at = AT - timedelta(minutes=2)
    await _insert_read(engine, read_at)

    await asyncio.gather(
        *(_api(engine).report_unhandled_error(FP, "GET /x", "r") for _ in range(2))
    )

    [row] = await _rows(engine)
    assert (row.read_at, row.occurrences) == (read_at, 3)


async def test_a_stale_mark_read_never_moves_the_first_read_time(engine: AsyncEngine):
    factory: async_sessionmaker[Any] = create_session_factory(engine)
    await _api(engine).report_unhandled_error(FP, "GET /x", "r")
    [row] = await _rows(engine)
    first = AT + timedelta(minutes=1)
    later = AT + timedelta(minutes=9)

    async with factory() as stale:
        stale_repo = SqlNotificationRepository(stale)
        loaded = await stale_repo.get(row.id)
        assert loaded is not None
        await stale.commit()  # the load's row lock ends here: the aggregate is now stale
        async with factory() as other, other.begin():
            other_repo = SqlNotificationRepository(other)
            winner = await other_repo.get(row.id)
            assert winner is not None
            winner.mark_read(first)
            await other_repo.save(winner)
        loaded.mark_read(later)
        await stale_repo.save(loaded)
        await stale.commit()

    [after] = await _rows(engine)
    assert after.read_at == first


class _SteppingBackClock:
    """Each reading is a minute earlier than the last: forces the clock order to invert."""

    def __init__(self) -> None:
        self._calls = 0

    def now(self) -> datetime:
        self._calls += 1
        return AT - timedelta(minutes=self._calls)

    def today(self) -> date:
        return self.now().date()


async def test_reports_whose_clock_readings_arrive_out_of_order_all_count(engine: AsyncEngine):
    api = SqlNotificationsApi(
        create_session_factory(engine), _SteppingBackClock(), Uuid7Generator()
    )

    await asyncio.gather(*(api.report_unhandled_error(FP, "GET /x", f"ref-{i}") for i in range(6)))

    [row] = await _rows(engine)
    assert row.occurrences == 6
