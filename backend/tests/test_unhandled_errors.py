"""Unhandled errors in requests and jobs become throttled notifications (spec 02, ticket 04).

Seam 1: a test-only route that raises, and a fake job, on real Postgres.
"""

import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from app.platform.app_factory import create_app
from app.platform.clock import FixedClock
from app.platform.errors import reporting_unhandled_errors
from app.platform.settings import Settings

AT = datetime(2026, 11, 24, 10, 0, tzinfo=UTC)
FAKE_DETAIL = "balance 1234.50 for IBAN-ish-secret"


class JobBrokeError(RuntimeError):
    pass


@pytest.fixture
async def engine(migrated_url: str):
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(text("TRUNCATE notifications.notification"))
    yield eng
    await eng.dispose()


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(AT)


@pytest.fixture
def app(migrated_url: str, clock: FixedClock, engine: AsyncEngine) -> FastAPI:
    application = create_app(
        Settings(db_password="test", database_url=migrated_url, events_dispatcher_enabled=False),
        clock,
    )

    @application.get("/boom/{thing_id}")
    async def boom(thing_id: str) -> None:  # pyright: ignore[reportUnusedFunction]
        raise RuntimeError(FAKE_DETAIL)

    return application


def _client(app: FastAPI) -> AsyncClient:
    return AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test"
    )


async def _rows(engine: AsyncEngine) -> list[Any]:
    async with AsyncSession(engine) as session:
        result = await session.execute(
            text(
                "SELECT kind, severity, title, message, occurrences, created_at "
                "FROM notifications.notification ORDER BY created_at, id"
            )
        )
        return list(result)


def _log_lines(capsys: pytest.CaptureFixture[str]) -> list[dict[str, Any]]:
    out = capsys.readouterr().out
    return [json.loads(line) for line in out.splitlines() if line.startswith("{")]


async def test_a_failing_request_gets_a_500_with_a_reference_and_one_notification(
    app: FastAPI, engine: AsyncEngine, capsys: pytest.CaptureFixture[str]
):
    async with _client(app) as c:
        r = await c.get("/boom/42", headers={"X-Correlation-ID": "cid-abc-123"})

    assert r.status_code == 500
    body = r.json()
    assert body["detail"] == "An unexpected error occurred."
    assert body["reference_id"] == "cid-abc-123"
    [row] = await _rows(engine)
    assert (row.kind, row.severity, row.title, row.occurrences) == (
        "unexpected_error",
        "error",
        "Unexpected error",
        1,
    )
    assert "/boom/{thing_id}" in row.message and "cid-abc-" in row.message
    assert FAKE_DETAIL not in row.message and "42" not in row.message
    [logged] = [line for line in _log_lines(capsys) if line["event"] == "unhandled_exception"]
    assert logged["correlation_id"] == "cid-abc-123"
    assert "RuntimeError" in logged["exception"]


async def test_ten_more_failures_within_the_hour_count_on_the_same_notification(
    app: FastAPI, engine: AsyncEngine, clock: FixedClock
):
    async with _client(app) as c:
        for _ in range(11):
            clock.advance(timedelta(minutes=1))
            assert (await c.get("/boom/1")).status_code == 500

    [row] = await _rows(engine)
    assert row.occurrences == 11


async def test_after_an_hour_the_next_failure_is_a_second_notification(
    app: FastAPI, engine: AsyncEngine, clock: FixedClock
):
    async with _client(app) as c:
        await c.get("/boom/1")
        clock.advance(timedelta(hours=1, minutes=1))
        await c.get("/boom/1")

    assert [row.occurrences for row in await _rows(engine)] == [1, 1]


async def test_a_failing_reporter_is_logged_and_the_request_still_gets_its_500(
    capsys: pytest.CaptureFixture[str],
):
    url = "postgresql+asyncpg://nobody:nopass@127.0.0.1:1/none"
    application = create_app(
        Settings(db_password="test", database_url=url, events_dispatcher_enabled=False)
    )

    @application.get("/boom")
    async def boom() -> None:  # pyright: ignore[reportUnusedFunction]
        raise RuntimeError(FAKE_DETAIL)

    async with _client(application) as c:
        r = await c.get("/boom")

    assert r.status_code == 500
    assert r.json()["reference_id"]
    events = [line["event"] for line in _log_lines(capsys)]
    assert "unhandled_exception" in events and "error_report_failed" in events


async def test_a_failing_job_raises_one_notification_naming_it_and_reraises(
    app: FastAPI, engine: AsyncEngine, capsys: pytest.CaptureFixture[str]
):
    run_id = UUID("abcdef01-2345-6789-abcd-ef0123456789")

    with pytest.raises(JobBrokeError):
        async with reporting_unhandled_errors(app.state.error_reporter, "job:test", run_id):
            raise JobBrokeError(FAKE_DETAIL)

    [row] = await _rows(engine)
    assert row.kind == "unexpected_error"
    assert "job:test" in row.message and "abcdef01" in row.message
    assert FAKE_DETAIL not in row.message
    [logged] = [line for line in _log_lines(capsys) if line["event"] == "unhandled_job_exception"]
    assert logged["run_id"] == str(run_id)


async def test_the_error_reporter_belongs_to_its_app_not_to_the_last_app_built(
    app: FastAPI, engine: AsyncEngine
):
    # Building a second app (here one whose database is unreachable) must not redirect the first.
    create_app(
        Settings(
            db_password="test",
            database_url="postgresql+asyncpg://nobody:nopass@127.0.0.1:1/none",
            events_dispatcher_enabled=False,
        )
    )

    async with _client(app) as c:
        assert (await c.get("/boom/1")).status_code == 500

    assert len(await _rows(engine)) == 1


async def test_without_a_correlation_id_the_500_carries_a_generated_reference_that_is_logged(
    app: FastAPI, engine: AsyncEngine, capsys: pytest.CaptureFixture[str]
):
    app.user_middleware.clear()  # no CorrelationIdMiddleware: the handler must make its own
    app.middleware_stack = None

    async with _client(app) as c:
        r = await c.get("/boom/1")

    reference = r.json()["reference_id"]
    assert reference and r.headers["X-Correlation-ID"] == reference
    [logged] = [line for line in _log_lines(capsys) if line["event"] == "unhandled_exception"]
    assert logged["correlation_id"] == reference
    [row] = await _rows(engine)
    assert reference in row.message
