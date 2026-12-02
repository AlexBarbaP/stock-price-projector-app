"""The Next-year preview through the HTTP API (spec 15): real Postgres, a fixed clock. Nothing is
stored and nothing is published."""

from datetime import UTC, datetime, timedelta

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.platform.clock import FixedClock
from tests.support.timings import report
from tests.valuation.projection_timing import time_call
from tests.withdrawal.fakes import OCTOBER_15, Put

NEXT_YEAR = "/api/v1/withdrawal/plan/next-year"
YEAR = "/api/v1/withdrawal/years/{}"
BUDGET_SECONDS = 1.0  # F36


_COUNTS = text(
    "SELECT (SELECT count(*) FROM withdrawal.plan_snapshot),"
    " (SELECT count(*) FROM withdrawal.outbox),"
    " (SELECT count(*) FROM withdrawal.withdrawal_year)"
)


async def _counts(engine: AsyncEngine) -> tuple[int, ...]:
    """Plan snapshot, outbox and Withdrawal year rows."""
    async with engine.connect() as conn:
        return tuple((await conn.execute(_COUNTS)).one())


async def test_a_next_year_target_gives_twelve_even_months(
    logged_in_client: AsyncClient, engine: AsyncEngine, clock: FixedClock, put: Put
):
    await put(YEAR.format(2027), json={"target": "10000"})
    await put(YEAR.format(2026), json={"target": "3000"})

    body = (await logged_in_client.get(NEXT_YEAR)).json()

    assert (body["year"], body["status"], body["target"], body["target_year"]) == (
        2027,
        "ok",
        "10000.00",
        2027,
    )
    amounts = [m["amount"] for m in body["months"]]
    assert amounts == ["833.33"] * 11 + ["833.37"]
    assert body["months"][0]["month"] == "2027-01"
    assert body["months"][11]["month"] == "2027-12"
    assert body["total"] == "10000.00"


async def test_only_the_current_year_prefills_from_it(
    logged_in_client: AsyncClient, engine: AsyncEngine, clock: FixedClock, put: Put
):
    await put(YEAR.format(2026), json={"target": "12000"})

    body = (await logged_in_client.get(NEXT_YEAR)).json()

    assert (body["year"], body["status"], body["target"], body["target_year"]) == (
        2027,
        "prefilled",
        "12000.00",
        2026,
    )
    assert [m["amount"] for m in body["months"]] == ["1000.00"] * 12


async def test_no_target_has_no_months(
    logged_in_client: AsyncClient, engine: AsyncEngine, clock: FixedClock
):
    body = (await logged_in_client.get(NEXT_YEAR)).json()

    assert body == {
        "year": 2027,
        "status": "no-target",
        "target": None,
        "target_year": None,
        "months": [],
        "total": "0.00",
    }


async def test_on_1_january_the_preview_year_moves_on(
    migrated_app: FastAPI,
    logged_in_client: AsyncClient,
    engine: AsyncEngine,
    clock: FixedClock,
    put: Put,
):
    migrated_app.state.session_idle_timeout = timedelta(days=365)  # the clock jumps ahead
    # 22:30 UTC on 31 December is 23:30 in Amsterdam; an hour later it is 1 January there.
    clock.advance(datetime(2026, 12, 31, 22, 30, tzinfo=UTC) - OCTOBER_15)
    await put(YEAR.format(2027), json={"target": "1200"})

    body = (await logged_in_client.get(NEXT_YEAR)).json()

    assert (body["year"], body["status"], body["target"]) == (2027, "ok", "1200.00")

    clock.advance(timedelta(hours=1))
    await put(YEAR.format(2028), json={"target": "6000"})
    body = (await logged_in_client.get(NEXT_YEAR)).json()

    assert (body["year"], body["status"], body["target"]) == (2028, "ok", "6000.00")


async def test_the_preview_stores_nothing_and_publishes_nothing(
    logged_in_client: AsyncClient, engine: AsyncEngine, clock: FixedClock, put: Put
):
    await put(YEAR.format(2027), json={"target": "10000"})
    before = await _counts(engine)

    assert (await logged_in_client.get(NEXT_YEAR)).status_code == 200

    after = await _counts(engine)
    assert after == before


async def test_the_preview_answers_within_the_budget(
    logged_in_client: AsyncClient, engine: AsyncEngine, clock: FixedClock, put: Put
):
    await put(YEAR.format(2027), json={"target": "10000"})

    response, best = await time_call(lambda: logged_in_client.get(NEXT_YEAR), BUDGET_SECONDS)

    report("Next-year preview endpoint", best, BUDGET_SECONDS)
    assert response.status_code == 200
    assert best < BUDGET_SECONDS
