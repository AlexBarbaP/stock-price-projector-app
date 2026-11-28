"""Taxation catches up on Portfolio history from before it subscribed (task 07-06, real Postgres).

Transactions are recorded, edited, deleted and imported over HTTP while no Taxation subscription
exists, and a dispatcher without them marks every event dispatched. The app's own dispatcher,
which has every module's subscriptions, then catches Taxation up: its projection must equal
Portfolio's holdings and the Box 3 estimate must show them.
"""

from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.platform.app_factory import collected_event_publishers
from app.platform.clock import FixedClock
from app.platform.database import create_session_factory
from app.platform.events.dispatcher import Dispatcher
from app.platform.settings import Settings
from app.portfolio.domain.imports import RowKind
from app.ports.events import Subscription
from app.taxation.adapters.inbound.events import subscriptions as taxation_subscriptions
from app.taxation.adapters.outbound.holding_movements import SqlSharesHeldReader
from tests.portfolio.conftest import add_tracked_symbol
from tests.portfolio.fakes import SwappableParser
from tests.portfolio.test_import_confirm_api import ISINS, account_fee, sid, trade, upload
from tests.support.events import truncate_event_tables

NOW = datetime(2026, 11, 25, 9, 0, tzinfo=UTC)
JAN_1 = date(2026, 1, 1)
VWCE, AGGH = sid(1), sid(2)


@pytest.fixture
async def engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(migrated_url)
    await _clear(eng)
    yield eng
    await _clear(eng)  # other suites assume no stored prices
    await eng.dispose()


async def _clear(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE portfolio.ledger, portfolio.transaction, portfolio.outbox,"
                " portfolio.outbox_delivery, portfolio.product_mapping, portfolio.import,"
                " marketdata.symbol, marketdata.price_daily,"
                " taxation.holding_movement"
            )
        )
        await truncate_event_tables(conn)


@pytest.fixture
def parser(migrated_app: FastAPI) -> SwappableParser:
    swappable = SwappableParser()
    migrated_app.state.statement_parsers = [swappable]
    return swappable


@pytest.fixture
async def client(
    engine: AsyncEngine, logged_in_client: AsyncClient, migrated_app: FastAPI
) -> AsyncClient:
    migrated_app.state.clock = FixedClock(NOW)
    await add_tracked_symbol(engine, VWCE, ISINS[0], "XETR")
    await add_tracked_symbol(engine, AGGH, ISINS[1], "XETR")
    return logged_in_client


def _buy(symbol: UUID, day: str, quantity: str, type: str = "buy") -> dict[str, Any]:
    return {
        "type": type,
        "trade_date": day,
        "symbol_id": str(symbol),
        "quantity": quantity,
        "price": "100",
        "fees": "1",
    }


async def _record(client: AsyncClient, body: dict[str, Any]) -> str:
    r = await client.post("/api/v1/transactions", json=body)
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def _record_and_sell(client: AsyncClient) -> str:
    """VWCE 10 - 3, AGGH 5; returns the AGGH buy's ID."""
    await _record(client, _buy(VWCE.value, "2025-03-03", "10"))
    aggh = await _record(client, _buy(AGGH.value, "2025-04-01", "5"))
    await _record(client, _buy(VWCE.value, "2025-06-02", "3", type="sell"))
    return aggh


async def _edit_delete_and_import(client: AsyncClient, parser: SwappableParser, aggh: str) -> None:
    """AGGH 5 edited to 7, a VWCE buy recorded and deleted, VWCE 4 and AGGH 1 imported."""
    r = await client.put(f"/api/v1/transactions/{aggh}", json=_buy(AGGH.value, "2025-04-01", "7"))
    assert r.status_code == 200, r.text
    gone = await _record(client, _buy(VWCE.value, "2025-07-01", "2"))
    assert (await client.delete(f"/api/v1/transactions/{gone}")).status_code == 204
    rows = [
        trade(RowKind.BUY, ISINS[0], "fp-vwce", quantity="4", on=date(2025, 8, 1)),
        trade(RowKind.BUY, ISINS[1], "fp-aggh", quantity="1", on=date(2025, 9, 1)),
    ]
    preview = await upload(client, parser, rows)
    r = await client.post(f"/api/v1/imports/{preview['id']}/confirm")
    assert r.status_code == 200, r.text


def _dispatcher(app: FastAPI, subscriptions: list[Subscription[Any]]) -> Dispatcher:
    return Dispatcher(
        app.state.session_factory,
        FixedClock(NOW),
        Settings(db_password="test"),
        collected_event_publishers(),
        subscriptions,
    )


async def _drain(dispatcher: Dispatcher) -> None:
    while (await dispatcher.run_once()).work_done:
        pass


async def _projected(engine: AsyncEngine) -> dict[UUID, Decimal]:
    async with create_session_factory(engine)() as session:
        held = await SqlSharesHeldReader(session).shares_before(JAN_1)
    return {s.value: q for s, q in held.items()}


async def _closes(engine: AsyncEngine, closes: dict[UUID, str]) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO marketdata.price_daily (symbol_id, day, adjusted_close, quoted_close)"
                " VALUES (:s, :d, :c, :c)"
            ),
            [{"s": s, "d": date(2025, 12, 31), "c": c} for s, c in closes.items()],
        )


async def _assert_projection_matches_holdings(client: AsyncClient, engine: AsyncEngine) -> None:
    """VWCE 10 - 3 + 4 = 11, AGGH 7 + 1 = 8, in Portfolio, Taxation and the Box 3 estimate."""
    holdings = (await client.get("/api/v1/holdings")).json()["rows"]
    shares = {UUID(row["symbol_id"]): Decimal(row["shares"]) for row in holdings}
    assert shares == {VWCE.value: Decimal("11"), AGGH.value: Decimal("8")}
    assert await _projected(engine) == shares
    await _closes(engine, {VWCE.value: "100", AGGH.value: "50"})
    r = await client.get("/api/v1/box3/estimates/2026")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["value_on_1_january"] == "1500.00"
    assert {(line["symbol_id"], line["shares"]) for line in body["lines"]} == {
        (str(VWCE.value), "11.000000"),
        (str(AGGH.value), "8.000000"),
    }


async def test_taxation_catches_up_on_portfolio_history_written_before_it_subscribed(
    client: AsyncClient, parser: SwappableParser, engine: AsyncEngine, migrated_app: FastAPI
):
    aggh = await _record_and_sell(client)
    await _edit_delete_and_import(client, parser, aggh)
    await _drain(_dispatcher(migrated_app, []))
    assert await _projected(engine) == {}

    await _drain(migrated_app.state.dispatcher)  # the app's dispatcher, Taxation subscribed

    await _assert_projection_matches_holdings(client, engine)


async def test_taxation_fills_in_the_events_it_missed_after_partial_delivery(
    client: AsyncClient, parser: SwappableParser, engine: AsyncEngine, migrated_app: FastAPI
):
    aggh = await _record_and_sell(client)
    await _drain(_dispatcher(migrated_app, []))  # before Taxation existed
    await _edit_delete_and_import(client, parser, aggh)
    without_catch_up = [replace(sub, catch_up=False) for sub in taxation_subscriptions()]
    await _drain(_dispatcher(migrated_app, without_catch_up))  # Taxation before the fix
    assert await _projected(engine) != {VWCE.value: Decimal("11"), AGGH.value: Decimal("8")}

    await _drain(migrated_app.state.dispatcher)

    await _assert_projection_matches_holdings(client, engine)


async def test_two_imports_in_one_batch_project_every_trade_and_a_marker_per_fee(
    client: AsyncClient, parser: SwappableParser, engine: AsyncEngine, migrated_app: FastAPI
):
    await _drain(migrated_app.state.dispatcher)  # nothing yet: later events arrive as one batch
    for n in (1, 2):
        rows = [
            trade(RowKind.BUY, ISINS[0], f"fp-buy-{n}", quantity="2", on=date(2025, 8, n)),
            replace(account_fee(f"fp-fee-{n}"), trade_date=date(2025, 9, n)),
        ]
        preview = await upload(client, parser, rows)
        r = await client.post(f"/api/v1/imports/{preview['id']}/confirm")
        assert r.status_code == 200, r.text

    await _drain(migrated_app.state.dispatcher)

    assert await _projected(engine) == {VWCE.value: Decimal("4")}
    async with engine.connect() as conn:
        markers = await conn.execute(
            text("SELECT count(*) FROM taxation.holding_movement WHERE shares_change = 0")
        )
        assert markers.scalar() == 2
