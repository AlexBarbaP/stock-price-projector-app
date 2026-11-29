"""The plan fields the plan screens need (spec 14 ticket 07) through the HTTP API: real Postgres,
fake `PortfolioApi` and `ValuationApi`, a fixed clock (Thursday 2026-10-15).

Expected values are worked by hand from E3: target 12,000, 9,000 sold before October, A 1,000
shares at a limit of 50.00 and a score of +60 (overpriced, x1.5)."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.platform.clock import FixedClock
from app.platform.events.dispatcher import Dispatcher
from app.portfolio.application.api import TransactionType
from tests.withdrawal.fakes import (
    OCTOBER_15,
    A,
    B,
    FakePortfolio,
    FakeValuation,
    Put,
    cash_flow,
    drain,
    holding,
)
from tests.withdrawal.fakes import valuation as window_valuation

PLAN = "/api/v1/withdrawal/plan"
YEAR = "/api/v1/withdrawal/years/{}"
SETTINGS = "/api/v1/withdrawal/settings"
DEFAULTS = "/api/v1/withdrawal/settings/defaults"
RESET = "/api/v1/withdrawal/settings/reset"


def _money(value: Any) -> Decimal | None:
    return None if value is None else Decimal(value)


async def _plan(client: AsyncClient) -> dict[str, Any]:
    r = await client.get(PLAN)
    assert r.status_code == 200
    return r.json()


async def test_the_summary_splits_the_year_into_withdrawn_planned_and_projected(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None
):
    await put(YEAR.format(2026), json={"target": "12000"})

    summary = (await _plan(logged_in_client))["summary"]

    assert {k: _money(summary[k]) for k in summary} == {
        "target": Decimal(12000),
        "withdrawn_so_far": Decimal(9000),
        "projected_year_end": Decimal(12000),
        "shortfall": Decimal(0),
        "progress": Decimal("0.75"),
        "dividends_included": Decimal(0),
        "still_planned": Decimal(3000),
        "planned_progress": Decimal("0.25"),
        "projected_progress": Decimal(1),
        "past_months": Decimal(9),
        "past_withdrawn_sales": Decimal(9000),
        "past_withdrawn_dividends": Decimal(0),
    }


async def test_each_month_explains_its_amount(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None
):
    """October: 3,000 left over 3 months, base 1,000.00, 1,500 -> 30 shares; nothing carried in,
    as no plan planned September. November: 1,500 over 2, base 750.00, 1,125 -> 22 shares,
    25.00 not covered. December: the 400.00 left -> 8 shares, and November's unsold 25.00
    carried in."""
    await put(YEAR.format(2026), json={"target": "12000"})

    months = (await _plan(logged_in_client))["months"]

    fields = (
        "still_to_withdraw_at_start",
        "base_amount",
        "carried_in",
        "not_covered",
    )
    assert [[_money(m[f]) for f in fields] for m in months[9:]] == [
        [Decimal(3000), Decimal(1000), Decimal(0), Decimal(0)],
        [Decimal(1500), Decimal(750), Decimal(0), Decimal(25)],
        [Decimal(400), Decimal(400), Decimal(25), Decimal(0)],
    ]
    assert [m["months_left"] for m in months[9:]] == [3, 2, 1]
    assert {(m["portfolio_label"], m["multiplier"]) for m in months[9:]} == {("overpriced", "1.50")}
    october = months[9]
    assert [(s["label"], s["score"], s["previous_shares"]) for s in october["sales"]] == [
        ("overpriced", 60, None)
    ]
    assert october["not_needed"] == []
    september = months[8]
    assert [september[f] for f in (*fields, "months_left", "not_needed")] == [None] * 6
    assert (september["portfolio_label"], september["multiplier"]) == (None, None)


async def test_past_months_split_sales_from_dividends(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
):
    portfolio.flows.append(cash_flow(date(2026, 5, 4), TransactionType.DIVIDEND, "250.00", A))
    await put(YEAR.format(2026), json={"target": "12000"})

    body = await _plan(logged_in_client)

    may, june = body["months"][4:6]
    assert (_money(may["withdrawn_sales"]), _money(may["withdrawn_dividends"])) == (0, 250)
    assert (_money(june["withdrawn_sales"]), _money(june["withdrawn_dividends"])) == (4000, 0)
    assert _money(body["summary"]["dividends_included"]) == Decimal(250)
    assert _money(body["summary"]["withdrawn_so_far"]) == Decimal(9250)


async def test_the_past_months_are_totalled_for_their_collapsed_row(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
):
    """January to September: 9,000 in sales and May's 250 in dividends; October's 40 in
    dividends belongs to the current month, not the past ones."""
    portfolio.flows.append(cash_flow(date(2026, 5, 4), TransactionType.DIVIDEND, "250.00", A))
    portfolio.flows.append(cash_flow(date(2026, 10, 2), TransactionType.DIVIDEND, "40.00", A))
    await put(YEAR.format(2026), json={"target": "12000"})

    summary = (await _plan(logged_in_client))["summary"]

    assert summary["past_months"] == 9
    assert _money(summary["past_withdrawn_sales"]) == Decimal(9000)
    assert _money(summary["past_withdrawn_dividends"]) == Decimal(250)
    assert _money(summary["dividends_included"]) == Decimal(290)


async def test_recorded_sales_come_from_the_portfolio_in_their_month(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
):
    sale = cash_flow(
        date(2026, 10, 2),
        TransactionType.SELL,
        "1179.25",
        A,
        quantity="12",
        price="98.4375",
        fees="2.00",
    )
    portfolio.flows.append(sale)
    await put(YEAR.format(2026), json={"target": "12000"})

    months = (await _plan(logged_in_client))["months"]

    assert months[9]["recorded"] == [
        {
            "transaction_id": str(sale.transaction_id),
            "symbol_id": str(A.value),
            "trade_date": "2026-10-02",
            "shares": "12.000000",
            "fill_price": "98.4375",
            "net_proceeds": "1179.25",
        }
    ]
    # E3's earlier sells carry no shares or price, so only October's shows.
    assert [len(m["recorded"]) for m in months] == [0] * 9 + [1, 0, 0]


async def test_eligible_etfs_not_needed_are_listed_with_their_label_and_score(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
    valuations: FakeValuation,
):
    """B (+40, limit 40) after A: A's 30 shares cover October's 1,500 exactly."""
    portfolio.rows.append(holding(B, "100", "4000.00"))
    valuations.items[B] = window_valuation(B, 40, "40.00")
    await put(YEAR.format(2026), json={"target": "12000"})

    october = (await _plan(logged_in_client))["months"][9]

    assert october["not_needed"] == [
        {"symbol_id": str(B.value), "label": "overpriced", "score": 40}
    ]


async def test_skipped_etfs_carry_the_label_and_score_of_the_snapshot(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
    valuations: FakeValuation,
):
    portfolio.rows.append(holding(B, "10", "400.00"))
    valuations.items[B] = window_valuation(B, -50, "39.00")
    await put(YEAR.format(2026), json={"target": "12000"})

    october = (await _plan(logged_in_client))["months"][9]

    assert october["skipped"] == [
        {"symbol_id": str(B.value), "reason": "underpriced", "label": "underpriced", "score": -50}
    ]


async def test_a_month_keeps_its_label_and_multiplier_after_the_current_label_changes(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    valuations: FakeValuation,
    clock: FixedClock,
):
    """October was planned overpriced (x1.50, base 1,000.00). In November A is on price, so
    November is on price x0.75, yet October stays as it was computed."""
    await put(YEAR.format(2026), json={"target": "12000"})
    clock.advance(datetime(2026, 11, 2, 9, 0, tzinfo=UTC) - OCTOBER_15)
    valuations.items = {A: window_valuation(A, 0, "50.0000")}

    months = (await _plan(logged_in_client))["months"]

    october, november = months[9:11]
    assert (october["kind"], october["portfolio_label"], october["multiplier"]) == (
        "past",
        "overpriced",
        "1.50",
    )
    assert _money(october["base_amount"]) == Decimal(1000)
    assert (november["portfolio_label"], november["multiplier"]) == ("on_price", "0.75")


async def test_a_month_left_unsold_carries_its_amount_into_the_next_one(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    clock: FixedClock,
):
    """October was planned at 1,500.00 and nothing was sold; in November the stored plan says
    so, and November carries in October's 1,500.00."""
    await put(YEAR.format(2026), json={"target": "12000"})
    clock.advance(datetime(2026, 11, 2, 9, 0, tzinfo=UTC) - OCTOBER_15)

    november = (await _plan(logged_in_client))["months"][10]

    assert _money(november["carried_in"]) == Decimal(1500)


async def test_a_changed_share_count_shows_the_previous_one(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    valuations: FakeValuation,
):
    """Overpriced, October sells 30 shares; on price (x0.75), 3,000 x 0.75 / 3 = 750 -> 15."""
    await put(YEAR.format(2026), json={"target": "12000"})
    valuations.items = {A: window_valuation(A, 0, "50.0000")}
    await put(YEAR.format(2026), json={"target": "12000"})

    sale = (await _plan(logged_in_client))["months"][9]["sales"][0]

    assert (Decimal(sale["shares"]), Decimal(sale["previous_shares"])) == (15, 30)


async def test_the_plan_carries_its_prices_as_of_and_whether_they_are_stale(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
    clock: FixedClock,
):
    """Wednesday's prices are fresh on Thursday; on the next Tuesday, Monday's close is missing."""
    wednesday = datetime(2026, 10, 14, 16, 0, tzinfo=UTC)
    portfolio.rows = [
        holding(A, "1000", "50000.00", wednesday),
        holding(B, "1", "10.00", datetime(2026, 10, 15, 8, 0, tzinfo=UTC)),
    ]
    await put(YEAR.format(2026), json={"target": "12000"})

    thursday = await _plan(logged_in_client)
    clock.advance(datetime(2026, 10, 20, 9, 0, tzinfo=UTC) - OCTOBER_15)
    tuesday = await _plan(logged_in_client)

    assert datetime.fromisoformat(thursday["prices_as_of"]) == wednesday
    assert thursday["prices_stale"] is False
    assert tuesday["snapshot_id"] == thursday["snapshot_id"]
    assert tuesday["prices_stale"] is True


async def test_fresh_prices_that_leave_the_plan_unchanged_are_not_stale(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
    clock: FixedClock,
):
    """Monday's close equals Wednesday's, so a recalculation on Tuesday stores no new snapshot;
    the plan's prices are still as of Monday and not stale."""
    portfolio.rows = [holding(A, "1000", "50000.00", datetime(2026, 10, 14, 16, 0, tzinfo=UTC))]
    await put(YEAR.format(2026), json={"target": "12000"})
    thursday = await _plan(logged_in_client)
    clock.advance(datetime(2026, 10, 20, 9, 0, tzinfo=UTC) - OCTOBER_15)
    monday = datetime(2026, 10, 19, 16, 0, tzinfo=UTC)
    portfolio.rows = [holding(A, "1000", "50000.00", monday)]
    await put(YEAR.format(2026), json={"target": "12000"})

    tuesday = await _plan(logged_in_client)

    assert tuesday["snapshot_id"] == thursday["snapshot_id"]
    assert datetime.fromisoformat(tuesday["prices_as_of"]) == monday
    assert tuesday["prices_stale"] is False


async def test_a_snapshot_stored_before_these_fields_reads_them_as_null(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
):
    portfolio.rows.append(holding(B, "100", "4000.00"))
    await put(YEAR.format(2026), json={"target": "12000"})
    async with engine.begin() as conn:
        for statement in _BEFORE_SPEC_14:
            await conn.execute(text(statement))

    body = await _plan(logged_in_client)

    assert (body["prices_as_of"], body["prices_stale"]) == (None, None)
    assert body["summary"]["dividends_included"] is None
    october = body["months"][9]
    nulls = (
        "portfolio_label",
        "multiplier",
        "base_amount",
        "still_to_withdraw_at_start",
        "carried_in",
        "withdrawn_sales",
        "withdrawn_dividends",
        "not_needed",
    )
    assert {f: october[f] for f in nulls} == dict.fromkeys(nulls)
    assert [(s["label"], s["score"]) for s in october["sales"]] == [(None, None)]
    assert [(k["label"], k["score"]) for k in october["skipped"]] == [(None, None)]
    assert _money(october["amount"]) == Decimal(1500)


_BEFORE_SPEC_14 = (
    "UPDATE withdrawal.plan_snapshot SET prices_as_of = NULL",
    "UPDATE withdrawal.plan_month SET portfolio_label = NULL, multiplier = NULL, "
    "base_amount = NULL, still_to_withdraw_at_start = NULL, carried_in = NULL, "
    "withdrawn_dividends = NULL, opening_amount = NULL",
    "UPDATE withdrawal.plan_sale SET label = NULL, score = NULL, previous_shares = NULL",
    "UPDATE withdrawal.plan_skip SET label = NULL, score = NULL",
    "DELETE FROM withdrawal.plan_not_needed",
)


async def test_the_scaling_defaults_are_served(logged_in_client: AsyncClient, engine: AsyncEngine):
    r = await logged_in_client.get(DEFAULTS)

    assert r.status_code == 200
    assert r.json()["scaling"] == {"overpriced": "1.50", "on_price": "0.75", "underpriced": "0.00"}


async def test_a_reset_restores_the_defaults_and_recalculates_the_plan(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None, dispatcher: Dispatcher
):
    await put(YEAR.format(2026), json={"target": "12000"})
    await put(
        SETTINGS, json={"scaling": {"overpriced": "2", "on_price": "1", "underpriced": "0.5"}}
    )

    r = await logged_in_client.post(RESET)
    await drain(dispatcher)

    assert r.status_code == 200
    defaults = {"scaling": {"overpriced": "1.50", "on_price": "0.75", "underpriced": "0.00"}}
    assert r.json()["scaling"] == defaults["scaling"]
    assert (await logged_in_client.get(SETTINGS)).json()["scaling"] == defaults["scaling"]
    body = await _plan(logged_in_client)
    assert body["trigger"] == "scaling-changed"
    assert body["multiplier"] == "1.50"


async def test_a_reset_at_the_defaults_changes_nothing(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    r = await logged_in_client.post(RESET)

    assert r.status_code == 200
    async with engine.connect() as conn:
        events = (await conn.execute(text("SELECT count(*) FROM withdrawal.outbox"))).scalar_one()
    assert events == 0


async def test_the_scaling_defaults_and_reset_need_a_session(client: AsyncClient):
    assert (await client.get(DEFAULTS)).status_code == 401
    assert (await client.post(RESET)).status_code == 401
