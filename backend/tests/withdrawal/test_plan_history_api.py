"""Plan history detail and one Plan snapshot by id through the HTTP API (spec 14): real
Postgres, fake `PortfolioApi` and `ValuationApi`, a fixed clock (2026-10-15).

E3 at a target of EUR 12,000 (overpriced, x 1.5): October EUR 1,500 = 30 shares, November
EUR 1,125 = 22, December EUR 400 = 8, all at the EUR 50 limit. At x 1 the EUR 3,000 left is
EUR 1,000 a month: 20 shares each month.
"""

from datetime import timedelta
from decimal import Decimal
from typing import Any
from uuid import uuid4

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from app.platform.clock import FixedClock
from tests.withdrawal.fakes import A, Put

PLAN = "/api/v1/withdrawal/plan"
HISTORY = "/api/v1/withdrawal/plan/history"
SNAPSHOT = "/api/v1/withdrawal/plan/history/{}"
YEAR = "/api/v1/withdrawal/years/{}"
SETTINGS = "/api/v1/withdrawal/settings"
SALES = "/api/v1/withdrawal/sales"
A_ID = str(A.value)


def _changes(detail: dict[str, Any]) -> list[tuple[int, str, Decimal, Decimal]]:
    return [
        (c["month"], c["symbol_id"], Decimal(c["previous_shares"]), Decimal(c["shares"]))
        for c in detail["share_changes"]
    ]


async def _history(client: AsyncClient, **params: Any) -> list[dict[str, Any]]:
    return (await client.get(HISTORY, params=params)).json()["items"]


async def test_the_first_snapshot_has_no_previous_one(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None
):
    await put(YEAR.format(2026), json={"target": "12000"})

    [entry] = await _history(logged_in_client)

    detail = entry["detail"]
    assert detail["sale"] is None
    assert (
        detail["previous_target"],
        detail["previous_portfolio_label"],
        detail["previous_multiplier"],
    ) == (None, None, None)
    assert detail["share_changes"] == []
    assert detail["suggestion_unchanged"] is False
    assert [(p["symbol_id"], Decimal(p["limit_price"])) for p in detail["limit_prices"]] == [
        (A_ID, Decimal(50))
    ]
    assert Decimal(detail["still_to_sell"]) == Decimal(1500)


async def test_a_scaling_change_names_the_old_multiplier_and_the_changed_share_counts(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None, clock: FixedClock
):
    await put(YEAR.format(2026), json={"target": "12000"})
    clock.advance(timedelta(minutes=5))
    await put(
        SETTINGS, json={"scaling": {"overpriced": "1", "on_price": "0.75", "underpriced": "0"}}
    )

    latest, _first = await _history(logged_in_client)

    assert latest["trigger"] == "scaling-changed"
    detail = latest["detail"]
    assert detail["previous_portfolio_label"] == "overpriced"
    assert Decimal(detail["previous_multiplier"]) == Decimal("1.5")
    assert Decimal(latest["multiplier"]) == Decimal(1)
    assert Decimal(detail["previous_target"]) == Decimal(12000)
    assert _changes(detail) == [
        (10, A_ID, Decimal(30), Decimal(20)),
        (11, A_ID, Decimal(22), Decimal(20)),
        (12, A_ID, Decimal(8), Decimal(20)),
    ]
    assert detail["suggestion_unchanged"] is False
    assert Decimal(detail["still_to_sell"]) == Decimal(1000)


async def test_a_target_change_names_the_previous_target(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None, clock: FixedClock
):
    await put(YEAR.format(2026), json={"target": "12000"})
    clock.advance(timedelta(minutes=5))
    await put(YEAR.format(2026), json={"target": "12010"})

    latest, _first = await _history(logged_in_client)

    assert latest["trigger"] == "target-changed"
    assert Decimal(latest["target"]) == Decimal(12010)
    assert Decimal(latest["detail"]["previous_target"]) == Decimal(12000)
    # EUR 10 more moves no whole share: the suggestion stands.
    assert latest["detail"]["share_changes"] == []
    assert latest["detail"]["suggestion_unchanged"] is True


async def test_a_sale_recorded_entry_carries_the_sale(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None
):
    await put(YEAR.format(2026), json={"target": "12000"})
    sale = {
        "symbol_id": A_ID,
        "trade_date": "2026-10-15",
        "quantity": "10",
        "price": "50.25",
        "fees": "2",
    }
    assert (await logged_in_client.post(SALES, json=sale)).status_code == 201

    latest, first = await _history(logged_in_client)

    assert latest["trigger"] == "sale-recorded"
    recorded = latest["detail"]["sale"]
    assert (recorded["symbol_id"], Decimal(recorded["shares"]), Decimal(recorded["price"])) == (
        A_ID,
        Decimal(10),
        Decimal("50.25"),
    )
    assert first["detail"]["sale"] is None


async def test_a_sale_finer_than_the_stored_scale_is_rounded_and_the_plan_stays_readable(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None
):
    """Price 4 dp, shares 6 dp (ADR 0004); a price that rounds to 0 names no sale rather
    than storing a snapshot no read could load."""
    await put(YEAR.format(2026), json={"target": "12000"})
    fine = {"symbol_id": A_ID, "trade_date": "2026-10-15", "fees": "0"}
    r = await logged_in_client.post(
        SALES, json=fine | {"quantity": "1.2345675", "price": "50.12345"}
    )
    assert r.status_code == 201
    assert r.json()["plan_pending"] is False
    recorded = (await _history(logged_in_client))[0]["detail"]["sale"]
    assert (Decimal(recorded["shares"]), Decimal(recorded["price"])) == (
        Decimal("1.234568"),
        Decimal("50.1234"),
    )

    r = await logged_in_client.post(SALES, json=fine | {"quantity": "100000", "price": "0.00004"})
    assert r.status_code == 201

    assert (await logged_in_client.get(PLAN)).status_code == 200
    latest = (await _history(logged_in_client))[0]
    assert latest["trigger"] == "sale-recorded"
    assert latest["detail"]["sale"] is None


async def test_one_snapshot_by_id_is_the_plan_as_it_was_with_its_change(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None, clock: FixedClock
):
    await put(YEAR.format(2026), json={"target": "12000"})
    first_plan = (await logged_in_client.get(PLAN)).json()
    clock.advance(timedelta(minutes=5))
    await put(
        SETTINGS, json={"scaling": {"overpriced": "1", "on_price": "0.75", "underpriced": "0"}}
    )
    latest, first = await _history(logged_in_client)

    old = (await logged_in_client.get(SNAPSHOT.format(first["snapshot_id"]))).json()
    new = (await logged_in_client.get(SNAPSHOT.format(latest["snapshot_id"]))).json()

    assert old["snapshot_id"] == first_plan["snapshot_id"]
    assert old["trigger"] == "target-changed"
    assert [m["sales"] for m in old["months"]] == [m["sales"] for m in first_plan["months"]]
    assert old["summary"] == first_plan["summary"]
    assert old["detail"] == first["detail"]
    assert new["detail"] == latest["detail"]
    assert Decimal(new["months"][9]["amount"]) == Decimal(1000)


async def test_an_unknown_snapshot_is_a_404_problem_and_a_bad_id_a_422(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    missing = await logged_in_client.get(SNAPSHOT.format(uuid4()))
    bad = await logged_in_client.get(SNAPSHOT.format("not-a-uuid"))

    assert missing.status_code == 404
    assert missing.headers["content-type"].startswith("application/problem+json")
    assert bad.status_code == 422


async def test_a_full_history_page_reads_its_details_in_batches(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None, clock: FixedClock
):
    """Six snapshots: a per-entry read of the previous snapshot would repeat a query shape
    more than three times and fail the N+1 detector."""
    targets = ["12000", "12500", "13000", "13500", "14000", "14500"]
    for target in targets:
        await put(YEAR.format(2026), json={"target": target})
        clock.advance(timedelta(minutes=5))

    entries = await _history(logged_in_client, limit=5)

    assert [Decimal(e["target"]) for e in entries] == [Decimal(t) for t in reversed(targets)][:5]
    assert [Decimal(e["detail"]["previous_target"]) for e in entries] == [
        Decimal(t) for t in reversed(targets)
    ][1:6]


async def test_history_endpoints_need_a_session(client: AsyncClient):
    assert (await client.get(HISTORY)).status_code == 401
    assert (await client.get(SNAPSHOT.format(uuid4()))).status_code == 401
