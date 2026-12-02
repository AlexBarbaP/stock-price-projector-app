"""Record a sale through the HTTP API (spec 10, seam 2): real Postgres, fake `PortfolioApi` and
`ValuationApi`, a fixed clock; plus one full-stack test on the real portfolio module."""

import asyncio
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.platform.clock import FixedClock
from app.platform.database import create_session_factory
from app.platform.events.dispatcher import Dispatcher
from app.platform.events.outbox import OutboxEventPublisher
from app.platform.ids import Uuid7Generator
from app.portfolio.application.api import (
    ConcurrentChangeError,
    NegativeHoldingError,
    SymbolNotTrackedError,
    TransactionRecorded,
    TransactionSnapshot,
    TransactionSource,
    TransactionType,
)
from app.shared_kernel.errors import InvalidValueError
from app.withdrawal.adapters.inbound.wiring import build_recalculate
from app.withdrawal.domain.plan_snapshot import PlanTrigger
from tests.portfolio.conftest import add_tracked_symbol
from tests.withdrawal.fakes import OCTOBER_15, A, FakePortfolio, FakeValuation, Put, drain, holding

PLAN = "/api/v1/withdrawal/plan"
YEAR = "/api/v1/withdrawal/years/{}"
SALES = "/api/v1/withdrawal/sales"
SALE: dict[str, Any] = {
    "symbol_id": str(A.value),
    "trade_date": "2026-10-15",
    "quantity": "10",
    "price": "50",
    "fees": "2",
}


async def _snapshot_count(engine: AsyncEngine) -> int:
    async with engine.connect() as conn:
        return (
            await conn.execute(text("SELECT count(*) FROM withdrawal.plan_snapshot"))
        ).scalar_one()


async def test_a_recorded_sale_returns_the_plan_counting_it_at_net_proceeds(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None, portfolio: FakePortfolio
):
    await put(YEAR.format(2026), json={"target": "12000"})

    r = await logged_in_client.post(SALES, json=SALE)

    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "ok"
    assert body["trigger"] == "sale-recorded"
    assert Decimal(body["summary"]["withdrawn_so_far"]) == Decimal("9498.00")
    assert len(portfolio.sells) == 1
    assert portfolio.sells[0].quantity == Decimal(10)
    assert portfolio.sells[0].trade_date == date(2026, 10, 15)
    assert body.pop("plan_pending") is False
    assert body == (await logged_in_client.get(PLAN)).json()


async def test_the_transaction_recorded_delivery_stores_no_second_snapshot(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
    dispatcher: Dispatcher,
):
    await put(YEAR.format(2026), json={"target": "12000"})
    await logged_in_client.post(SALES, json=SALE)
    stored = await _snapshot_count(engine)
    recorded = TransactionRecorded(
        event_id=uuid4(),
        occurred_at=OCTOBER_15,
        transaction=TransactionSnapshot(
            transaction_id=uuid4(),
            type=TransactionType.SELL,
            symbol_id=A.value,
            trade_date=date(2026, 10, 15),
            quantity=Decimal(10),
            price=Decimal(50),
            amount=Decimal(500),
            fees=Decimal(2),
            source=TransactionSource.MANUAL,
        ),
    )

    async with create_session_factory(engine)() as session, session.begin():
        await OutboxEventPublisher(session, "portfolio").publish(recorded)
    await drain(dispatcher)

    assert await _snapshot_count(engine) == stored


async def test_an_oversell_is_a_422_problem_with_the_portfolios_message(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None, portfolio: FakePortfolio
):
    await put(YEAR.format(2026), json={"target": "12000"})
    before = await _snapshot_count(engine)
    error = NegativeHoldingError(date(2026, 10, 15), Decimal(5), Decimal(10))
    portfolio.sell_error = error

    r = await logged_in_client.post(SALES, json=SALE)

    assert r.status_code == 422
    assert r.headers["content-type"].startswith("application/problem+json")
    body = r.json()
    assert body["detail"] == str(error)
    assert body["type"].endswith("negative-holding")
    assert (body["held"], body["requested"], body["trade_date"]) == (
        "5.000000",
        "10.000000",
        "2026-10-15",
    )
    assert await _snapshot_count(engine) == before


async def test_an_untracked_symbol_is_a_field_error(
    logged_in_client: AsyncClient, engine: AsyncEngine, portfolio: FakePortfolio
):
    portfolio.sell_error = SymbolNotTrackedError()

    r = await logged_in_client.post(SALES, json=SALE)

    assert r.status_code == 422
    assert r.json()["errors"][0]["loc"] == ["body", "symbol_id"]


async def test_a_portfolio_validation_refusal_is_a_422(
    logged_in_client: AsyncClient, engine: AsyncEngine, portfolio: FakePortfolio
):
    portfolio.sell_error = InvalidValueError("The trade date is in the future.")

    r = await logged_in_client.post(SALES, json=SALE)

    assert r.status_code == 422
    assert r.json()["errors"][0]["msg"] == "The trade date is in the future."


@pytest.mark.parametrize(
    "change",
    [{"quantity": "0"}, {"price": "-1"}, {"fees": "-0.01"}, {"symbol_id": "nope"}, {"extra": 1}],
)
async def test_invalid_input_is_refused_before_the_portfolio(
    logged_in_client: AsyncClient,
    engine: AsyncEngine,
    portfolio: FakePortfolio,
    change: dict[str, Any],
):
    r = await logged_in_client.post(SALES, json=SALE | change)

    assert r.status_code == 422
    assert portfolio.sells == []


async def test_a_sale_needs_a_session(migrated_app: FastAPI):
    async with AsyncClient(
        transport=ASGITransport(app=migrated_app), base_url="https://test"
    ) as anonymous:
        r = await anonymous.post(SALES, json=SALE)

    assert r.status_code == 401


async def test_without_a_target_the_sale_is_recorded_and_the_plan_says_no_target(
    logged_in_client: AsyncClient,
    engine: AsyncEngine,
    portfolio: FakePortfolio,
    valuations: FakeValuation,
    clock: FixedClock,
):
    r = await logged_in_client.post(SALES, json=SALE)

    assert r.status_code == 201
    assert r.json()["status"] == "no-target"
    assert len(portfolio.sells) == 1


async def test_full_stack_sale_is_listed_and_counted_as_withdrawn(
    migrated_app: FastAPI,
    migrated_url: str,
    logged_in_client: AsyncClient,
    engine: AsyncEngine,
    valuations: FakeValuation,
    clock: FixedClock,
):
    # No `portfolio` fixture: the app's real PortfolioApi records the sell.
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE portfolio.ledger, portfolio.transaction, portfolio.outbox,"
                " portfolio.outbox_delivery, portfolio.product_mapping, marketdata.symbol"
            )
        )
    await add_tracked_symbol(eng, A)
    await eng.dispose()
    tx = "/api/v1/transactions"
    buy = {
        "type": "buy",
        "trade_date": "2026-10-01",
        "symbol_id": str(A.value),
        "quantity": "100",
        "price": "50",
        "fees": "0",
    }
    assert (await logged_in_client.post(tx, json=buy)).status_code == 201
    assert (await logged_in_client.put(YEAR.format(2026), json={"target": "12000"})).is_success

    r = await logged_in_client.post(SALES, json=SALE | {"trade_date": "2026-10-10"})

    assert r.status_code == 201
    assert Decimal(r.json()["summary"]["withdrawn_so_far"]) == Decimal("498.00")
    listed = (await logged_in_client.get(tx)).json()["items"]
    sells = [t for t in listed if t["type"] == "sell"]
    assert len(sells) == 1
    assert sells[0]["amount"] == "500.00"
    assert sells[0]["fees"] == "2.00"


async def test_a_concurrent_conflict_is_a_409_problem(
    logged_in_client: AsyncClient, engine: AsyncEngine, portfolio: FakePortfolio
):
    portfolio.sell_error = ConcurrentChangeError()

    r = await logged_in_client.post(SALES, json=SALE)

    assert r.status_code == 409
    assert r.headers["content-type"].startswith("application/problem+json")


async def test_a_failing_recalculation_after_the_sale_still_answers_201_with_plan_pending(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
    valuations: FakeValuation,
):
    await put(YEAR.format(2026), json={"target": "12000"})
    stored = await _snapshot_count(engine)
    valuations.unavailable = True

    r = await logged_in_client.post(SALES, json=SALE)

    assert r.status_code == 201
    body = r.json()
    assert body["plan_pending"] is True
    assert body["status"] == "ok"
    assert body["trigger"] == "target-changed"  # the latest stored plan
    assert len(portfolio.sells) == 1
    assert await _snapshot_count(engine) == stored


async def test_a_pending_plan_with_a_target_but_no_stored_plan_never_says_no_target(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
    valuations: FakeValuation,
):
    await put(YEAR.format(2026), json={"target": "12000"})
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM withdrawal.plan_snapshot"))
    valuations.unavailable = True

    r = await logged_in_client.post(SALES, json=SALE)

    assert r.status_code == 201
    body = r.json()
    assert body["plan_pending"] is True
    assert body["status"] == "ok"
    assert body["snapshot_id"] is None
    assert body["months"] == []
    assert len(portfolio.sells) == 1


async def test_two_concurrent_recalculations_store_one_snapshot(
    migrated_app: FastAPI,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
    valuations: FakeValuation,
    clock: FixedClock,
):
    await put(YEAR.format(2026), json={"target": "12000"})
    before = await _snapshot_count(engine)
    portfolio.rows = [holding(A, "900", "45000.00")]  # new inputs, as after a sale
    valuations.delay = 0.3  # widens the window between reading the inputs and storing

    async def recalculate() -> object:
        factory = migrated_app.state.session_factory
        async with factory() as session, session.begin():
            return await build_recalculate(
                session, portfolio, valuations, clock, Uuid7Generator(), lambda: None
            ).execute(PlanTrigger.TRANSACTIONS_CHANGED)

    results = await asyncio.gather(recalculate(), recalculate())

    assert sum(r is not None for r in results) == 1
    assert await _snapshot_count(engine) == before + 1


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="L34: open leftover; a fix needs an ADR 0052 decision (see the task 14-26 leftover)",
)
async def test_a_transaction_recorded_handler_winning_the_year_lock_still_leaves_the_sale_stored(
    logged_in_client: AsyncClient,
    migrated_app: FastAPI,
    engine: AsyncEngine,
    put: Put,
    e3: None,
    portfolio: FakePortfolio,
    valuations: FakeValuation,
    clock: FixedClock,
):
    """L34 (review 12-r1 N1): the dispatcher's recalculation takes the year lock first, right
    after the sale is recorded, and stores the plan as `transactions-changed`; the request's own
    recalculation then finds equal inputs and stores nothing, so no snapshot names the sale.

    `engine` empties the withdrawal tables first: a `sale-recorded` snapshot left by an earlier
    test would otherwise show up in the history and make this test pass in some orders."""
    await put(YEAR.format(2026), json={"target": "12000"})
    record_sell = portfolio.record_sell

    async def dispatcher_wins(command: Any) -> Any:
        result = await record_sell(command)
        factory = migrated_app.state.session_factory
        async with factory() as session, session.begin():
            await build_recalculate(
                session, portfolio, valuations, clock, Uuid7Generator(), lambda: None
            ).execute(PlanTrigger.TRANSACTIONS_CHANGED)
        return result

    portfolio.record_sell = dispatcher_wins  # type: ignore[method-assign]  # pyright: ignore[reportAttributeAccessIssue]

    assert (await logged_in_client.post(SALES, json=SALE)).status_code == 201

    history = (await logged_in_client.get("/api/v1/withdrawal/plan/history")).json()
    stored = [e["detail"]["sale"] for e in history["items"]]
    assert any(s is not None for s in stored)
