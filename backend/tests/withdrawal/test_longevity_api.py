"""The Longevity projection and the Lifetime snapshots through the HTTP API (spec 11, seam 3):
real Postgres, fake `PortfolioApi` and `MarketdataApi`, the real `simulate_gbm`, a fixed clock.

E3's holdings priced flat: A 1,000 shares at EUR 50 = EUR 50,000. At EUR 12,000 a year
(EUR 1,000 a month) that pays 50 months = 4.2 years; at EUR 6,000 (EUR 500) 100 months = 8.3.
"""

from decimal import Decimal
from uuid import uuid4

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from app.platform.app_factory import create_app
from app.platform.database import create_session_factory
from app.platform.events.dispatcher import Dispatcher
from app.platform.events.outbox import OutboxEventPublisher
from app.platform.settings import Settings
from app.shared_kernel.currency import Currency
from app.shared_kernel.money import Money
from app.withdrawal.adapters.outbound.lifetime_snapshots import SqlLifetimeSnapshots
from app.withdrawal.application.api import PlanRecalculated
from app.withdrawal.domain.lifetime_snapshot import LifetimeSnapshot
from app.withdrawal.domain.longevity import LongevityResult
from app.withdrawal.domain.plan_snapshot import PlanTrigger
from tests.withdrawal.fakes import OCTOBER_15, A, FakeMarketdata, FakePortfolio, Put, drain

LONGEVITY = "/api/v1/withdrawal/longevity"
SNAPSHOTS = "/api/v1/withdrawal/lifetime-snapshots"
YEAR = "/api/v1/withdrawal/years/{}"


async def test_longevity_at_the_saved_target(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    marketdata: FakeMarketdata,
) -> None:
    marketdata.flat(A, "50")
    assert (await put(YEAR.format(2026), json={"target": "12000"})).is_success

    r = await logged_in_client.get(LONGEVITY)

    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert Decimal(body["target"]) == Decimal(12000)
    assert body["what_if"] is False
    for case in ("median", "pessimistic"):
        assert Decimal(body[case]["years"]) == Decimal("4.2")
        assert body[case]["months"] == 50
        assert body[case]["beyond_horizon"] is False
    assert (body["paths"], body["horizon_months"], body["pessimistic_percentile"]) == (
        10_000,
        600,
        10,
    )
    assert body["history_start"] == "2026-01-05"
    assert body["last_price_date"] == "2026-01-16"
    assert Decimal(body["drift_annual"]) == 0
    assert Decimal(body["volatility_annual"]) == 0


async def test_a_what_if_target_is_projected_but_never_stored(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    marketdata: FakeMarketdata,
) -> None:
    marketdata.flat(A, "50")
    assert (await put(YEAR.format(2026), json={"target": "12000"})).is_success

    what_if = (await logged_in_client.get(LONGEVITY, params={"target": "600"})).json()
    saved = (await logged_in_client.get(LONGEVITY)).json()
    year = (await logged_in_client.get(YEAR.format(2026))).json()

    assert what_if["what_if"] is True
    assert what_if["median"]["beyond_horizon"] is True
    assert Decimal(what_if["median"]["years"]) == Decimal("50.0")
    assert Decimal(saved["target"]) == Decimal(12000)
    assert Decimal(year["target"]) == Decimal(12000)
    snapshots = (await logged_in_client.get(SNAPSHOTS)).json()["items"]
    assert [Decimal(s["target"]) for s in snapshots] == [Decimal(12000)]


async def test_without_a_target_the_status_is_no_target(
    logged_in_client: AsyncClient, engine: AsyncEngine, portfolio: FakePortfolio
) -> None:
    body = (await logged_in_client.get(LONGEVITY)).json()

    assert body["status"] == "no-target"
    assert body["median"] is None


async def test_no_holdings_last_zero_years(
    logged_in_client: AsyncClient, engine: AsyncEngine, portfolio: FakePortfolio
) -> None:
    body = (await logged_in_client.get(LONGEVITY, params={"target": "10000"})).json()

    assert body["status"] == "ok"
    assert Decimal(body["median"]["years"]) == 0
    assert body["history_start"] is None


async def test_an_invalid_what_if_target_is_a_problem(
    logged_in_client: AsyncClient, engine: AsyncEngine
) -> None:
    for bad in ("-1", "abc", "1.234", "NaN"):
        r = await logged_in_client.get(LONGEVITY, params={"target": bad})

        assert r.status_code == 422, bad
        assert r.headers["content-type"].startswith("application/problem+json")
        assert r.json()["errors"][0]["loc"] == ["query", "target"]


async def test_both_endpoints_need_a_session(client: AsyncClient) -> None:
    assert (await client.get(LONGEVITY)).status_code == 401
    assert (await client.get(SNAPSHOTS)).status_code == 401


async def test_a_recalculated_plan_stores_one_lifetime_snapshot_for_its_year(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    marketdata: FakeMarketdata,
) -> None:
    marketdata.flat(A, "50")

    assert (await put(YEAR.format(2026), json={"target": "12000"})).is_success

    r = await logged_in_client.get(SNAPSHOTS)
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) == 1
    snapshot = items[0]
    assert (snapshot["year"], Decimal(snapshot["target"])) == (2026, Decimal(12000))
    assert Decimal(snapshot["median"]["years"]) == Decimal("4.2")
    assert Decimal(snapshot["pessimistic"]["years"]) == Decimal("4.2")
    assert snapshot["horizon_months"] == 600
    assert snapshot["computed_at"] == OCTOBER_15.isoformat().replace("+00:00", "Z")


async def _publish_plan_recalculated(engine: AsyncEngine, year: int) -> None:
    event = PlanRecalculated(
        event_id=uuid4(),
        occurred_at=OCTOBER_15,
        snapshot_id=uuid4(),
        year=year,
        plan_month=f"{year}-10",
        trigger=PlanTrigger.TRANSACTIONS_CHANGED,
        current_month_sales=(),
    )
    async with create_session_factory(engine)() as session, session.begin():
        await OutboxEventPublisher(session, "withdrawal").publish(event)


async def test_plan_recalculated_twice_keeps_the_same_row(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    marketdata: FakeMarketdata,
    dispatcher: Dispatcher,
) -> None:
    marketdata.flat(A, "50")
    assert (await put(YEAR.format(2026), json={"target": "12000"})).is_success
    first = (await logged_in_client.get(SNAPSHOTS)).json()["items"]

    await _publish_plan_recalculated(engine, 2026)
    await drain(dispatcher)

    assert (await logged_in_client.get(SNAPSHOTS)).json()["items"] == first


async def test_a_new_saved_target_replaces_the_years_snapshot(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    marketdata: FakeMarketdata,
) -> None:
    marketdata.flat(A, "50")
    assert (await put(YEAR.format(2026), json={"target": "12000"})).is_success

    assert (await put(YEAR.format(2026), json={"target": "6000"})).is_success

    items = (await logged_in_client.get(SNAPSHOTS)).json()["items"]
    assert [(s["year"], Decimal(s["median"]["years"])) for s in items] == [(2026, Decimal("8.3"))]


async def test_without_price_history_no_snapshot_is_stored(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None
) -> None:
    assert (await put(YEAR.format(2026), json={"target": "12000"})).is_success

    assert (await logged_in_client.get(SNAPSHOTS)).json()["items"] == []
    body = (await logged_in_client.get(LONGEVITY)).json()
    assert body["status"] == "no-history"


async def _store_snapshot(engine: AsyncEngine, year: int) -> None:
    snapshot = LifetimeSnapshot(
        year, Money(Decimal(12000), Currency("EUR")), LongevityResult.no_holdings(600), OCTOBER_15
    )
    async with create_session_factory(engine)() as session, session.begin():
        await SqlLifetimeSnapshots(session).save(snapshot)


async def test_snapshots_page_latest_year_first(
    logged_in_client: AsyncClient, engine: AsyncEngine
) -> None:
    for year in (2024, 2025, 2026):
        await _store_snapshot(engine, year)

    first = (await logged_in_client.get(SNAPSHOTS, params={"limit": 2})).json()
    second = (
        await logged_in_client.get(SNAPSHOTS, params={"limit": 2, "cursor": first["next_cursor"]})
    ).json()

    assert [s["year"] for s in first["items"]] == [2026, 2025]
    assert [s["year"] for s in second["items"]] == [2024]
    assert second["next_cursor"] is None


async def test_an_invalid_snapshot_cursor_is_a_problem(
    logged_in_client: AsyncClient, engine: AsyncEngine
) -> None:
    r = await logged_in_client.get(SNAPSHOTS, params={"cursor": "bm9wZQ=="})

    assert r.status_code == 422
    assert r.json()["errors"][0]["loc"] == ["query", "cursor"]


async def test_a_recalculated_plan_of_another_year_stores_no_snapshot(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    marketdata: FakeMarketdata,
    dispatcher: Dispatcher,
) -> None:
    """The projection runs on today's holdings, so only this year's snapshot is refreshed."""
    marketdata.flat(A, "50")
    assert (await put(YEAR.format(2025), json={"target": "12000"})).is_success

    await _publish_plan_recalculated(engine, 2025)
    await drain(dispatcher)

    assert (await logged_in_client.get(SNAPSHOTS)).json()["items"] == []


async def test_each_app_owns_its_longevity_cache(migrated_url: str) -> None:
    first = create_app(Settings(db_password="test", database_url=migrated_url))
    second = create_app(Settings(db_password="test", database_url=migrated_url))

    assert first.state.longevity_cache is not second.state.longevity_cache
