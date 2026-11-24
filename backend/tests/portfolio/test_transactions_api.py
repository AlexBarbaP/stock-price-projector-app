"""POST /transactions on real Postgres (HTTP seam), N+1 detector on."""

import asyncio
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.portfolio.adapters.outbound.ledgers import SqlLedgerRepository
from app.shared_kernel import SymbolId
from tests.portfolio.builders import OTHER_SYMBOL, SYMBOL
from tests.portfolio.conftest import add_tracked_symbol

PROBLEM = "application/problem+json"
URL = "/api/v1/transactions"
SYMBOL_ID = str(SYMBOL.value)

FEE: dict[str, Any] = {"type": "fee", "trade_date": "2026-11-20", "amount": "4.5"}
BUY: dict[str, Any] = {
    "type": "buy",
    "trade_date": "2026-11-20",
    "symbol_id": SYMBOL_ID,
    "quantity": "10",
    "price": "100.5",
    "fees": "2",
}


@pytest.fixture
async def client(portfolio_engine: AsyncEngine, logged_in_client: AsyncClient) -> AsyncClient:
    await add_tracked_symbol(portfolio_engine)
    return logged_in_client


async def test_a_buy_answers_201_with_the_stored_values_rounded(client: AsyncClient):
    r = await client.post(
        URL, json=BUY | {"quantity": "1.0000005", "price": "10.12345", "fees": "0.125"}
    )

    assert r.status_code == 201
    body = r.json()
    UUID(body["id"])
    assert body | {"id": "x"} == {
        "id": "x",
        "type": "buy",
        "trade_date": "2026-11-20",
        "symbol_id": SYMBOL_ID,
        "quantity": "1.000000",
        "price": "10.1234",
        "amount": "10.12",
        "fees": "0.12",
        "source": "manual",
        "external_reference": None,
    }


async def test_a_sell_within_the_holding_answers_201(client: AsyncClient):
    await client.post(URL, json=BUY)

    r = await client.post(URL, json=BUY | {"type": "sell", "quantity": "4", "price": "110"})

    assert r.status_code == 201
    assert r.json()["type"] == "sell"
    assert r.json()["amount"] == "440.00"


async def test_a_dividend_takes_an_amount_only(client: AsyncClient):
    r = await client.post(
        URL,
        json={
            "type": "dividend",
            "trade_date": "2026-11-20",
            "symbol_id": SYMBOL_ID,
            "amount": "12.345",
        },
    )

    assert r.status_code == 201
    assert r.json() | {"id": "x"} == {
        "id": "x",
        "type": "dividend",
        "trade_date": "2026-11-20",
        "symbol_id": SYMBOL_ID,
        "quantity": None,
        "price": None,
        "amount": "12.34",
        "fees": "0.00",
        "source": "manual",
        "external_reference": None,
    }


async def test_a_fee_may_have_no_symbol(client: AsyncClient):
    r = await client.post(URL, json={"type": "fee", "trade_date": "2026-11-20", "amount": "4.5"})

    assert r.status_code == 201
    assert r.json()["symbol_id"] is None
    assert r.json()["amount"] == "4.50"


@pytest.mark.parametrize(
    ("missing", "body"),
    [
        ("price", BUY),
        ("quantity", BUY),
        ("symbol_id", BUY),
        ("trade_date", BUY),
        ("amount", {"type": "dividend", "trade_date": "2026-11-20", "symbol_id": SYMBOL_ID}),
        ("amount", {"type": "fee", "trade_date": "2026-11-20"}),
        ("symbol_id", {"type": "dividend", "trade_date": "2026-11-20", "amount": "1"}),
    ],
)
async def test_a_missing_type_specific_field_is_a_422_validation_problem(
    client: AsyncClient, missing: str, body: dict[str, Any]
):
    r = await client.post(URL, json={k: v for k, v in body.items() if k != missing})

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    assert any(missing in e["loc"] for e in r.json()["errors"])


async def test_a_field_the_type_does_not_take_is_a_422(client: AsyncClient):
    r = await client.post(
        URL,
        json={
            "type": "dividend",
            "trade_date": "2026-11-20",
            "symbol_id": SYMBOL_ID,
            "amount": "1",
            "quantity": "3",
        },
    )

    assert r.status_code == 422


@pytest.mark.parametrize("quantity", ["0", "-1", "0.0000001"])
async def test_a_quantity_that_is_not_positive_is_a_422(client: AsyncClient, quantity: str):
    r = await client.post(URL, json=BUY | {"quantity": quantity})

    assert r.status_code == 422


async def test_a_non_eur_amount_is_a_422(client: AsyncClient):
    r = await client.post(URL, json=BUY | {"currency": "USD"})

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)


async def test_an_unknown_type_is_a_422(client: AsyncClient):
    assert (await client.post(URL, json=BUY | {"type": "split"})).status_code == 422


async def test_an_untracked_symbol_is_a_422_problem_and_nothing_is_stored(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    r = await client.post(URL, json=BUY | {"symbol_id": str(OTHER_SYMBOL.value)})

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    assert any("symbol_id" in e["loc"] for e in r.json()["errors"])
    assert await _count(portfolio_engine, "transaction") == 0


async def test_an_oversell_is_a_422_negative_holding_problem_with_the_quantities(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    await client.post(URL, json=BUY)

    r = await client.post(URL, json=BUY | {"type": "sell", "quantity": "10.5", "price": "110"})

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    body = r.json()
    assert body["type"] == "negative-holding"
    assert (body["held"], body["requested"]) == ("10.000000", "10.500000")
    assert body["trade_date"] == "2026-11-20"
    assert await _count(portfolio_engine, "transaction") == 1
    assert await _count(portfolio_engine, "outbox") == 1


async def test_a_recorded_transaction_has_its_event_in_the_outbox(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    await client.post(URL, json=BUY)

    async with portfolio_engine.connect() as conn:
        row = (await conn.execute(text("SELECT event_type, payload FROM portfolio.outbox"))).one()
    assert row.event_type == "portfolio.TransactionRecorded"
    assert row.payload["transaction"]["symbol_id"] == SYMBOL_ID
    assert row.payload["transaction"]["amount"] == "1005.00"


async def test_two_requests_loading_the_account_ledger_one_wins_and_the_other_gets_409(
    client: AsyncClient,
    migrated_app: FastAPI,
    portfolio_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
):
    # The account ledger has no Symbol to lock, so only the version check separates the two.
    barrier = asyncio.Barrier(2)
    real_get = SqlLedgerRepository.get

    async def get_then_wait(self: SqlLedgerRepository, symbol_id: SymbolId | None):
        ledger = await real_get(self, symbol_id)
        await asyncio.wait_for(barrier.wait(), timeout=10)
        return ledger

    monkeypatch.setattr(SqlLedgerRepository, "get", get_then_wait)

    first, second = await asyncio.gather(client.post(URL, json=FEE), client.post(URL, json=FEE))

    assert sorted([first.status_code, second.status_code]) == [201, 409]
    loser = first if first.status_code == 409 else second
    assert loser.headers["content-type"].startswith(PROBLEM)
    assert await _count(portfolio_engine, "transaction") == 1
    assert await _count(portfolio_engine, "outbox") == 1


async def test_the_endpoint_needs_a_session(migrated_app: FastAPI):
    from httpx import ASGITransport

    async with AsyncClient(
        transport=ASGITransport(app=migrated_app), base_url="https://test"
    ) as anonymous:
        assert (await anonymous.post(URL, json=BUY)).status_code == 401


_COUNTS = {
    "transaction": text("SELECT count(*) FROM portfolio.transaction"),
    "outbox": text("SELECT count(*) FROM portfolio.outbox"),
}


async def _count(engine: AsyncEngine, table: str) -> int:
    async with engine.connect() as conn:
        return int(await conn.scalar(_COUNTS[table]) or 0)


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"quantity": "0.0000001"}, "quantity"),
        ({"price": "0.00001"}, "price"),
    ],
)
async def test_a_trade_value_that_rounds_to_zero_is_a_validation_problem_on_its_field(
    client: AsyncClient, change: dict[str, Any], field: str
):
    r = await client.post(URL, json=BUY | change)

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    body = r.json()
    assert body["status"] == 422
    assert [e["loc"] for e in body["errors"]] == [["body", field]]
    assert body["errors"][0]["type"] == "invalid_transaction"
    assert body["errors"][0]["msg"]


async def test_an_amount_that_rounds_to_zero_is_a_validation_problem_on_amount(
    client: AsyncClient,
):
    r = await client.post(
        URL,
        json={
            "type": "dividend",
            "trade_date": "2026-11-20",
            "symbol_id": SYMBOL_ID,
            "amount": "0.001",
        },
    )

    assert r.status_code == 422
    assert [e["loc"] for e in r.json()["errors"]] == [["body", "amount"]]


# --- POST /transactions/preview (ticket 10) --------------------------------------------------

PREVIEW_URL = "/api/v1/transactions/preview"


async def test_a_preview_answers_the_amount_rounded_to_the_cent(client: AsyncClient):
    r = await client.post(PREVIEW_URL, json=BUY | {"quantity": "1.5", "price": "10.005"})

    assert r.status_code == 200
    assert r.json() == {"amount": "15.01"}


async def test_a_preview_stores_and_publishes_nothing(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    buy = await client.post(PREVIEW_URL, json=BUY)
    oversell = await client.post(PREVIEW_URL, json=BUY | {"type": "sell"})

    assert buy.status_code == 200
    assert oversell.status_code == 422
    assert await _count(portfolio_engine, "transaction") == 0
    assert await _count(portfolio_engine, "outbox") == 0


async def test_a_preview_of_an_oversell_is_the_negative_holding_problem(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    await client.post(URL, json=BUY)

    r = await client.post(PREVIEW_URL, json=BUY | {"type": "sell", "quantity": "10.5"})

    assert r.status_code == 422
    body = r.json()
    assert body["type"] == "negative-holding"
    assert (body["held"], body["requested"]) == ("10.000000", "10.500000")
    assert body["trade_date"] == "2026-11-20"
    assert await _count(portfolio_engine, "transaction") == 1
    assert await _count(portfolio_engine, "outbox") == 1


async def test_a_preview_with_bad_values_is_a_validation_problem(client: AsyncClient):
    r = await client.post(PREVIEW_URL, json=BUY | {"quantity": "0"})

    assert r.status_code == 422
    assert any("quantity" in e["loc"] for e in r.json()["errors"])


async def test_a_preview_of_an_untracked_symbol_is_a_422(client: AsyncClient):
    r = await client.post(PREVIEW_URL, json=BUY | {"symbol_id": str(OTHER_SYMBOL.value)})

    assert r.status_code == 422
    assert any("symbol_id" in e["loc"] for e in r.json()["errors"])


async def test_a_preview_while_editing_ignores_the_transaction_being_replaced(client: AsyncClient):
    await client.post(URL, json=BUY)
    sell = (await client.post(URL, json=BUY | {"type": "sell", "quantity": "10"})).json()

    edited = BUY | {"type": "sell", "price": "5"}
    r = await client.post(PREVIEW_URL, params={"transaction_id": sell["id"]}, json=edited)

    assert r.status_code == 200
    assert r.json() == {"amount": "50.00"}


async def test_a_preview_of_an_edit_refuses_a_changed_type_like_the_edit(client: AsyncClient):
    await client.post(URL, json=BUY)
    buy = (await client.post(URL, json=BUY)).json()
    sell = BUY | {"type": "sell"}

    r = await client.post(PREVIEW_URL, params={"transaction_id": buy["id"]}, json=sell)
    edit = await client.put(f"{URL}/{buy['id']}", json=sell)

    assert r.status_code == edit.status_code == 422
    assert r.json()["detail"] == edit.json()["detail"]


async def test_a_preview_of_an_edit_refuses_a_changed_symbol_like_the_edit(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    await add_tracked_symbol(portfolio_engine, OTHER_SYMBOL)
    buy = (await client.post(URL, json=BUY)).json()
    moved = BUY | {"symbol_id": str(OTHER_SYMBOL.value)}

    r = await client.post(PREVIEW_URL, params={"transaction_id": buy["id"]}, json=moved)
    edit = await client.put(f"{URL}/{buy['id']}", json=moved)

    assert r.status_code == edit.status_code == 422
    assert r.json()["detail"] == edit.json()["detail"]


async def test_a_preview_of_an_edit_to_an_untracked_symbol_is_the_edits_refusal(
    client: AsyncClient,
):
    buy = (await client.post(URL, json=BUY)).json()
    moved = BUY | {"symbol_id": str(OTHER_SYMBOL.value)}

    r = await client.post(PREVIEW_URL, params={"transaction_id": buy["id"]}, json=moved)
    edit = await client.put(f"{URL}/{buy['id']}", json=moved)

    assert r.status_code == edit.status_code == 422
    # Same problem body; only `instance` (the request path) differs.
    assert r.json() | {"instance": ""} == edit.json() | {"instance": ""}
