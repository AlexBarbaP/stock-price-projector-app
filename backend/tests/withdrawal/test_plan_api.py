"""The current Withdrawal plan and its history through the HTTP API (spec 10, seam 2): real
Postgres, fake `PortfolioApi` and `ValuationApi`, a fixed clock. Expected values are the
spec's hand-worked examples E3 and E4."""

from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.platform.clock import FixedClock
from app.platform.database import create_session_factory
from app.platform.events.dispatcher import Dispatcher
from app.platform.events.outbox import OutboxEventPublisher
from app.platform.ids import Uuid7Generator
from app.platform.settings import Settings
from app.portfolio.application.api import (
    ImportedTransaction,
    TransactionDeleted,
    TransactionEdited,
    TransactionRecorded,
    TransactionsImported,
    TransactionSnapshot,
    TransactionSource,
    TransactionType,
)
from app.ports.events import DomainEvent
from app.shared_kernel.currency import Currency
from app.valuation.application.api import SellWindow, ValuationSettingsChanged
from app.withdrawal.adapters.inbound.events import subscriptions
from tests.support.n_plus_one import query_budget
from tests.withdrawal.fakes import FakePortfolio, FakeValuation, cash_flow, holding, symbol
from tests.withdrawal.fakes import valuation as window_valuation

PLAN = "/api/v1/withdrawal/plan"
HISTORY = "/api/v1/withdrawal/plan/history"
YEAR = "/api/v1/withdrawal/years/{}"
SETTINGS = "/api/v1/withdrawal/settings"

A = symbol(0xA)
B = symbol(0xB)
C = symbol(0xC)
OCTOBER_15 = datetime(2026, 10, 15, 10, 0, tzinfo=UTC)


@pytest.fixture
async def engine(migrated_url: str, logged_in_client: AsyncClient) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(
            text("TRUNCATE withdrawal.withdrawal_year, withdrawal.plan_snapshot CASCADE")
        )
        await conn.execute(text("TRUNCATE withdrawal.outbox, withdrawal.inbox CASCADE"))
        await conn.execute(text("TRUNCATE portfolio.outbox, portfolio.outbox_delivery CASCADE"))
        await conn.execute(text("TRUNCATE valuation.outbox, valuation.outbox_delivery CASCADE"))
        await conn.execute(
            text(
                "UPDATE withdrawal.withdrawal_settings "
                "SET overpriced = 1.5, on_price = 0.75, underpriced = 0"
            )
        )
    yield eng
    await eng.dispose()


@pytest.fixture
def portfolio(migrated_app: FastAPI) -> FakePortfolio:
    fake = FakePortfolio()
    migrated_app.state.portfolio_api = fake
    return fake


@pytest.fixture
def valuations(migrated_app: FastAPI) -> FakeValuation:
    fake = FakeValuation()
    migrated_app.state.valuation_api = fake
    return fake


@pytest.fixture
def clock(migrated_app: FastAPI) -> FixedClock:
    fixed = FixedClock(OCTOBER_15)
    migrated_app.state.clock = fixed
    return fixed


type Put = Callable[..., Awaitable[Response]]


@pytest.fixture
def dispatcher(
    migrated_app: FastAPI, portfolio: FakePortfolio, valuations: FakeValuation, clock: FixedClock
) -> Dispatcher:
    """The withdrawal subscriptions on the fakes and the fixed clock."""
    return Dispatcher(
        migrated_app.state.session_factory,
        clock,
        Settings(db_password="test"),
        ["withdrawal", "portfolio", "valuation"],
        subscriptions(lambda: portfolio, lambda: valuations, Uuid7Generator(), lambda: None),
    )


async def drain(dispatcher: Dispatcher) -> None:
    while True:
        with query_budget():
            if not (await dispatcher.run_once()).work_done:
                return


@pytest.fixture
def put(logged_in_client: AsyncClient, dispatcher: Dispatcher) -> Put:
    """PUT, then deliver the events it published (the plan recalculates in the handler)."""

    async def put_and_dispatch(url: str, json: dict[str, Any]) -> Response:
        r = await logged_in_client.put(url, json=json)
        await drain(dispatcher)
        return r

    return put_and_dispatch


@pytest.fixture
def e3(portfolio: FakePortfolio, valuations: FakeValuation, clock: FixedClock) -> None:
    """E3: target 12,000, 9,000 sold before October, A 1,000 shares at 50, score +60, high 50."""
    portfolio.rows = [holding(A, "1000", "50000.00")]
    portfolio.flows = [
        cash_flow(date(2026, 3, 2), TransactionType.SELL, "5000.00", A),
        cash_flow(date(2026, 6, 1), TransactionType.SELL, "4000.00", A),
        cash_flow(date(2026, 6, 1), TransactionType.BUY, "-700.00", A),
    ]
    valuations.items = {A: window_valuation(A, 60, "50.0000")}


def _sales(month: dict[str, Any]) -> list[tuple[str, Decimal, Decimal]]:
    return [
        (s["symbol_id"], Decimal(s["shares"]), Decimal(s["limit_price"])) for s in month["sales"]
    ]


async def test_e3_overpriced_plan_through_the_api(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
    valuations: FakeValuation,
):
    assert (await put(YEAR.format(2026), json={"target": "12000"})).is_success

    r = await logged_in_client.get(PLAN)

    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["year"] == 2026
    assert body["trigger"] == "target-changed"
    assert body["portfolio_label"] == "overpriced"
    assert Decimal(body["multiplier"]) == Decimal("1.5")
    summary = {k: Decimal(v) for k, v in body["summary"].items()}
    assert summary == {
        "target": Decimal(12000),
        "withdrawn_so_far": Decimal(9000),
        "projected_year_end": Decimal(12000),
        "shortfall": Decimal(0),
    }
    months = body["months"]
    assert [m["month"] for m in months] == list(range(1, 13))
    assert [m["kind"] for m in months[8:11]] == ["past", "current", "future"]
    assert Decimal(months[2]["withdrawn"]) == Decimal(5000)
    assert months[2]["sales"] == []
    october, november, december = months[9:]
    assert Decimal(october["amount"]) == Decimal(1500)
    assert _sales(october) == [(str(A.value), Decimal(30), Decimal(50))]
    assert Decimal(november["amount"]) == Decimal(1125)
    assert _sales(november) == [(str(A.value), Decimal(22), Decimal(50))]
    assert Decimal(december["amount"]) == Decimal(400)
    assert _sales(december) == [(str(A.value), Decimal(8), Decimal(50))]
    assert portfolio.holdings_calls == 1
    assert len(portfolio.cash_flow_periods) == 1
    assert valuations.calls == [((A,), SellWindow.months(1))]


async def test_e4_ordering_exhausted_holdings_limit_rounding_and_underpriced_skip(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    portfolio: FakePortfolio,
    valuations: FakeValuation,
    clock: FixedClock,
):
    # December of the year before: the session (logged in at the real time) stays live.
    clock.advance(datetime(2025, 12, 10, 10, 0, tzinfo=UTC) - OCTOBER_15)
    portfolio.rows = [
        holding(C, "10", "400.00"),
        holding(A, "10", "600.00"),
        holding(B, "100", "4000.00"),
    ]
    portfolio.flows = [cash_flow(date(2025, 5, 4), TransactionType.SELL, "11000.00", A)]
    valuations.items = {
        A: window_valuation(A, 60, "61.237"),
        B: window_valuation(B, 40, "41.999"),
        C: window_valuation(C, -50, "39.00"),
    }
    await put(YEAR.format(2025), json={"target": "12000.00"})

    body = (await logged_in_client.get(PLAN)).json()

    assert body["year"] == 2025
    assert body["portfolio_score"] == 35
    assert body["portfolio_label"] == "overpriced"
    december = body["months"][11]
    assert december["kind"] == "current"
    assert Decimal(december["amount"]) == Decimal(1000)
    assert _sales(december) == [
        (str(A.value), Decimal(10), Decimal("61.23")),
        (str(B.value), Decimal(9), Decimal("41.99")),
    ]
    assert [Decimal(s["amount"]) for s in december["sales"]] == [
        Decimal("612.30"),
        Decimal("377.91"),
    ]
    assert december["skipped"] == [{"symbol_id": str(C.value), "reason": "underpriced"}]
    assert Decimal(december["planned_proceeds"]) == Decimal("990.21")
    assert Decimal(body["summary"]["projected_year_end"]) == Decimal("11990.21")
    assert Decimal(body["summary"]["shortfall"]) == Decimal("9.79")


async def test_no_target_answers_200_with_no_months_and_stores_nothing(
    logged_in_client: AsyncClient, engine: AsyncEngine, e3: None
):
    r = await logged_in_client.get(PLAN)

    assert r.status_code == 200
    assert r.json()["status"] == "no-target"
    assert r.json()["year"] == 2026
    assert r.json()["months"] == []
    assert (await logged_in_client.get(HISTORY)).json()["items"] == []
    assert await _outbox_events(engine) == []


async def test_a_target_for_another_year_does_not_recalculate(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None, portfolio: FakePortfolio
):
    await put(YEAR.format(2027), json={"target": "5000"})

    assert portfolio.holdings_calls == 0
    assert await _snapshot_count(engine) == 0


async def test_the_first_view_computes_and_stores_a_snapshot(
    logged_in_client: AsyncClient, engine: AsyncEngine, e3: None
):
    async with engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO withdrawal.withdrawal_year VALUES (2026, 12000, true)")
        )

    first = (await logged_in_client.get(PLAN)).json()
    second = (await logged_in_client.get(PLAN)).json()

    assert first["trigger"] == "first-view"
    assert second["snapshot_id"] == first["snapshot_id"]
    assert await _snapshot_count(engine) == 1


async def test_the_same_inputs_twice_store_one_snapshot_and_one_event(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None
):
    await put(YEAR.format(2026), json={"target": "12000"})
    await put(YEAR.format(2026), json={"target": "12000"})
    await put(
        SETTINGS, json={"scaling": {"overpriced": "1.5", "on_price": "0.75", "underpriced": "0"}}
    )

    assert await _snapshot_count(engine) == 1
    assert len(await _outbox_events(engine)) == 1


async def test_plan_recalculated_is_in_the_outbox_with_the_current_month_sales(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None
):
    await put(YEAR.format(2026), json={"target": "12000"})
    plan = (await logged_in_client.get(PLAN)).json()

    [(event_type, payload)] = await _outbox_events(engine)

    assert event_type == "withdrawal.PlanRecalculated"
    assert payload["snapshot_id"] == plan["snapshot_id"]
    assert payload["year"] == 2026
    assert payload["plan_month"] == "2026-10"
    assert payload["trigger"] == "target-changed"
    assert [
        (s["symbol_id"], Decimal(s["shares"]), Decimal(s["limit_price"]))
        for s in payload["current_month_sales"]
    ] == [(str(A.value), Decimal(30), Decimal(50))]


async def test_a_scaling_change_recalculates_and_history_lists_latest_first(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None, clock: FixedClock
):
    await put(YEAR.format(2026), json={"target": "12000"})
    clock.advance(timedelta(minutes=5))
    await put(
        SETTINGS, json={"scaling": {"overpriced": "1", "on_price": "0.75", "underpriced": "0"}}
    )
    clock.advance(timedelta(minutes=5))
    await put(YEAR.format(2026), json={"target": "13000"})

    plan = (await logged_in_client.get(PLAN)).json()
    first_page = (await logged_in_client.get(HISTORY, params={"limit": 2})).json()
    second_page = (
        await logged_in_client.get(
            HISTORY, params={"limit": 2, "cursor": first_page["next_cursor"]}
        )
    ).json()

    assert Decimal(plan["months"][9]["amount"]) == Decimal("1333.33")  # 4,000 x 1 / 3
    triggers = [i["trigger"] for i in first_page["items"] + second_page["items"]]
    assert triggers == ["target-changed", "scaling-changed", "target-changed"]
    assert first_page["items"][0]["snapshot_id"] == plan["snapshot_id"]
    assert [Decimal(i["target"]) for i in first_page["items"]] == [Decimal(13000), Decimal(12000)]
    assert second_page["next_cursor"] is None


async def test_an_invalid_history_cursor_is_a_422_problem(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    r = await logged_in_client.get(HISTORY, params={"cursor": "not-a-cursor"})

    assert r.status_code == 422
    assert r.headers["content-type"].startswith("application/problem+json")


async def test_dividends_count_only_when_the_flag_is_on(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
):
    portfolio.flows.append(cash_flow(date(2026, 4, 1), TransactionType.DIVIDEND, "1000.00", A))

    await put(YEAR.format(2026), json={"target": "12000"})
    on = (await logged_in_client.get(PLAN)).json()
    await put(YEAR.format(2026), json={"target": "12000", "dividends_count": False})
    off = (await logged_in_client.get(PLAN)).json()

    assert Decimal(on["summary"]["withdrawn_so_far"]) == Decimal(10000)
    assert Decimal(off["summary"]["withdrawn_so_far"]) == Decimal(9000)


async def test_a_high_target_outside_euro_gives_no_limit_price(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    valuations: FakeValuation,
):
    valuations.items = {A: window_valuation(A, 60, "50", currency=Currency("USD"))}

    await put(YEAR.format(2026), json={"target": "12000"})
    october = (await logged_in_client.get(PLAN)).json()["months"][9]

    assert october["sales"] == []
    assert october["skipped"] == [{"symbol_id": str(A.value), "reason": "no-limit-price"}]


async def test_months_follow_the_amsterdam_date(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None, clock: FixedClock
):
    # 22:30 UTC on 30 September is already 1 October in Amsterdam (CEST, UTC+2).
    clock.advance(datetime(2026, 9, 30, 22, 30, tzinfo=UTC) - OCTOBER_15)

    await put(YEAR.format(2026), json={"target": "12000"})
    body = (await logged_in_client.get(PLAN)).json()

    assert body["plan_month"] == "2026-10"
    assert body["months"][9]["kind"] == "current"


async def test_ten_held_symbols_are_read_in_one_batch_without_n_plus_one(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    portfolio: FakePortfolio,
    valuations: FakeValuation,
    clock: FixedClock,
):
    held = [symbol(100 + n) for n in range(10)]
    portfolio.rows = [holding(s, "100", "5000.00") for s in held]
    valuations.items = {s: window_valuation(s, 50 + n, "50.00") for n, s in enumerate(held)}

    await put(YEAR.format(2026), json={"target": "60000"})
    body = (await logged_in_client.get(PLAN)).json()

    assert body["status"] == "ok"
    assert any(m["sales"] for m in body["months"][9:])
    assert len(valuations.calls) == 1
    assert len(valuations.calls[0][0]) == 10
    assert portfolio.holdings_calls == 1


async def _snapshot_count(engine: AsyncEngine) -> int:
    async with engine.connect() as conn:
        return (
            await conn.execute(text("SELECT count(*) FROM withdrawal.plan_snapshot"))
        ).scalar_one()


async def _outbox_events(engine: AsyncEngine) -> list[tuple[str, dict[str, Any]]]:
    async with engine.connect() as conn:
        rows = await conn.execute(
            text(
                "SELECT event_type, payload FROM withdrawal.outbox"
                " WHERE event_type = 'withdrawal.PlanRecalculated' ORDER BY occurred_at"
            )
        )
        return [(r[0], r[1]) for r in rows]


async def test_a_target_put_recalculates_only_when_its_event_is_dispatched(
    logged_in_client: AsyncClient, engine: AsyncEngine, e3: None, dispatcher: Dispatcher
):
    r = await logged_in_client.put(YEAR.format(2026), json={"target": "12000"})

    assert r.status_code == 200
    assert await _snapshot_count(engine) == 0
    await drain(dispatcher)
    assert await _snapshot_count(engine) == 1
    assert (await logged_in_client.get(PLAN)).json()["trigger"] == "target-changed"


async def test_a_failed_recalculation_keeps_the_saved_target(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
):
    portfolio.unavailable = True

    r = await put(YEAR.format(2026), json={"target": "12000"})

    assert r.status_code == 200
    assert await _snapshot_count(engine) == 0
    assert Decimal((await logged_in_client.get(YEAR.format(2026))).json()["target"]) == 12000


async def test_a_new_month_recomputes_instead_of_serving_last_months_plan(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None, clock: FixedClock
):
    await put(YEAR.format(2026), json={"target": "12000"})
    october = (await logged_in_client.get(PLAN)).json()
    clock.advance(datetime(2026, 11, 2, 9, 0, tzinfo=UTC) - OCTOBER_15)

    november = (await logged_in_client.get(PLAN)).json()

    assert october["plan_month"] == "2026-10"
    assert november["plan_month"] == "2026-11"
    assert november["trigger"] == "first-view"
    assert november["months"][9]["kind"] == "past"
    assert november["months"][10]["kind"] == "current"
    assert await _snapshot_count(engine) == 2


def _snapshot(day: date) -> TransactionSnapshot:
    return TransactionSnapshot(
        transaction_id=uuid4(),
        type=TransactionType.SELL,
        symbol_id=A.value,
        trade_date=day,
        quantity=Decimal(1),
        price=Decimal(50),
        amount=Decimal(50),
        fees=Decimal(0),
        source=TransactionSource.MANUAL,
    )


def _event[E: DomainEvent](cls: type[E], **fields: Any) -> E:
    return cls(event_id=uuid4(), occurred_at=OCTOBER_15, **fields)  # type: ignore[call-arg]


async def _publish(engine: AsyncEngine, schema: str, event: DomainEvent) -> None:
    async with create_session_factory(engine)() as session, session.begin():
        await OutboxEventPublisher(session, schema).publish(event)


async def _latest_trigger(engine: AsyncEngine) -> str | None:
    async with engine.connect() as conn:
        return (
            await conn.execute(
                text(
                    "SELECT trigger FROM withdrawal.plan_snapshot ORDER BY created_at DESC LIMIT 1"
                )
            )
        ).scalar_one_or_none()


def _in_current_year() -> list[tuple[str, str, DomainEvent]]:
    day = date(2026, 10, 14)
    imported = ImportedTransaction(
        transaction_id=uuid4(),
        type=TransactionType.SELL,
        symbol_id=A.value,
        trade_date=day,
        quantity=Decimal(1),
    )
    return [
        (
            "portfolio",
            "transactions-changed",
            _event(TransactionRecorded, transaction=_snapshot(day)),
        ),
        (
            "portfolio",
            "transactions-changed",
            _event(TransactionEdited, before=_snapshot(date(2025, 12, 1)), after=_snapshot(day)),
        ),
        (
            "portfolio",
            "transactions-changed",
            _event(TransactionDeleted, transaction=_snapshot(day)),
        ),
        (
            "portfolio",
            "transactions-changed",
            _event(
                TransactionsImported,
                import_id=uuid4(),
                source=TransactionSource.DEGIRO_IMPORT,
                transactions=(imported,),
            ),
        ),
        (
            "valuation",
            "valuation-settings-changed",
            _event(ValuationSettingsChanged, settings_version=2, changed=("weights",)),
        ),
    ]


@pytest.mark.parametrize("index", range(5))
async def test_each_input_event_stores_one_new_snapshot_with_its_trigger(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
    dispatcher: Dispatcher,
    clock: FixedClock,
    index: int,
):
    await put(YEAR.format(2026), json={"target": "12000"})
    clock.advance(timedelta(minutes=5))
    portfolio.rows = [holding(A, "900", "45000.00")]  # the event's change shows in the inputs
    schema, trigger, event = _in_current_year()[index]

    await _publish(engine, schema, event)
    await drain(dispatcher)

    assert await _snapshot_count(engine) == 2
    assert await _latest_trigger(engine) == trigger


async def test_an_event_that_changes_nothing_stores_no_snapshot(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None, dispatcher: Dispatcher
):
    await put(YEAR.format(2026), json={"target": "12000"})

    # One event per drain: five different handlers never share a batch, so draining them
    # together would legitimately recalculate five times and trip the N+1 detector. The
    # same-type burst has its own test.
    for _schema, _trigger, event in _in_current_year():
        await _publish(engine, _schema, event)
        await drain(dispatcher)

    assert await _snapshot_count(engine) == 1


async def test_the_same_event_delivered_twice_gives_one_snapshot(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
    dispatcher: Dispatcher,
):
    await put(YEAR.format(2026), json={"target": "12000"})
    portfolio.rows = [holding(A, "900", "45000.00")]
    event = _event(TransactionRecorded, transaction=_snapshot(date(2026, 10, 14)))

    await _publish(engine, "portfolio", event)
    await drain(dispatcher)
    async with engine.begin() as conn:  # the outbox row is delivered again
        await conn.execute(text("DELETE FROM withdrawal.inbox"))
        await conn.execute(
            text("UPDATE portfolio.outbox_delivery SET status = 'pending', next_attempt_at = now()")
        )
    await drain(dispatcher)

    assert await _snapshot_count(engine) == 2


async def test_a_back_dated_transaction_that_changes_holdings_stores_a_snapshot(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
    dispatcher: Dispatcher,
    clock: FixedClock,
):
    await put(YEAR.format(2026), json={"target": "12000"})
    clock.advance(timedelta(minutes=5))
    portfolio.rows = [holding(A, "900", "45000.00")]

    await _publish(
        engine, "portfolio", _event(TransactionRecorded, transaction=_snapshot(date(2025, 6, 1)))
    )
    await drain(dispatcher)

    assert await _snapshot_count(engine) == 2
    assert await _latest_trigger(engine) == "transactions-changed"


async def test_a_back_dated_transaction_that_changes_nothing_stores_no_snapshot(
    logged_in_client: AsyncClient, put: Put, engine: AsyncEngine, e3: None, dispatcher: Dispatcher
):
    await put(YEAR.format(2026), json={"target": "12000"})

    await _publish(
        engine, "portfolio", _event(TransactionRecorded, transaction=_snapshot(date(2025, 6, 1)))
    )
    await drain(dispatcher)

    assert await _snapshot_count(engine) == 1


async def test_a_burst_of_events_of_one_type_recalculates_once(
    logged_in_client: AsyncClient,
    put: Put,
    engine: AsyncEngine,
    e3: None,
    portfolio: FakePortfolio,
    dispatcher: Dispatcher,
    clock: FixedClock,
):
    await put(YEAR.format(2026), json={"target": "12000"})
    clock.advance(timedelta(minutes=5))
    portfolio.rows = [holding(A, "900", "45000.00")]
    calls = portfolio.holdings_calls

    for day in (date(2026, 10, 1), date(2026, 10, 2), date(2025, 5, 3), date(2026, 10, 4)):
        await _publish(engine, "portfolio", _event(TransactionRecorded, transaction=_snapshot(day)))
    await drain(dispatcher)  # under the N+1 detector: a per-event handler would fail here

    assert portfolio.holdings_calls == calls + 1
    assert await _snapshot_count(engine) == 2
