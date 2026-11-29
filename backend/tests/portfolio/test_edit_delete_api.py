"""PUT and DELETE /transactions/{id} on real Postgres (HTTP seam), N+1 detector on."""

import asyncio
from collections.abc import Coroutine
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.portfolio.adapters.outbound.ledgers import SqlLedgerRepository
from app.shared_kernel import SymbolId
from tests.portfolio.builders import OTHER_SYMBOL, SYMBOL
from tests.portfolio.conftest import add_tracked_symbol

PROBLEM = "application/problem+json"
URL = "/api/v1/transactions"
SYMBOL_ID = str(SYMBOL.value)

BUY: dict[str, Any] = {
    "type": "buy",
    "trade_date": "2026-01-10",
    "symbol_id": SYMBOL_ID,
    "quantity": "10",
    "price": "100",
    "fees": "2",
}
SELL: dict[str, Any] = BUY | {"type": "sell", "trade_date": "2026-02-10", "price": "110"}
DIVIDEND: dict[str, Any] = {
    "type": "dividend",
    "trade_date": "2026-03-01",
    "symbol_id": SYMBOL_ID,
    "amount": "12.00",
}
SYMBOL_FEE: dict[str, Any] = {
    "type": "fee",
    "trade_date": "2026-03-02",
    "symbol_id": SYMBOL_ID,
    "amount": "3.00",
}
ACCOUNT_FEE: dict[str, Any] = {"type": "fee", "trade_date": "2026-03-03", "amount": "4.00"}


@pytest.fixture
async def client(portfolio_engine: AsyncEngine, logged_in_client: AsyncClient) -> AsyncClient:
    await add_tracked_symbol(portfolio_engine)
    return logged_in_client


async def _create(client: AsyncClient, body: dict[str, Any]) -> str:
    r = await client.post(URL, json=body)
    assert r.status_code == 201
    return r.json()["id"]


@pytest.mark.parametrize(
    ("body", "change", "field", "expected"),
    [
        (BUY, {"quantity": "12.5", "price": "90.12345", "fees": "1"}, "amount", "1126.54"),
        (SELL, {"quantity": "5", "trade_date": "2026-02-11"}, "amount", "550.00"),
        (DIVIDEND, {"amount": "15.555"}, "amount", "15.56"),
        (SYMBOL_FEE, {"amount": "3.5"}, "amount", "3.50"),
        (ACCOUNT_FEE, {"amount": "9", "trade_date": "2026-03-05"}, "amount", "9.00"),
    ],
)
async def test_an_edit_of_each_type_answers_200_with_the_stored_values(
    client: AsyncClient, body: dict[str, Any], change: dict[str, Any], field: str, expected: str
):
    if body is SELL:
        await _create(client, BUY)
    tx_id = await _create(client, body)

    r = await client.put(f"{URL}/{tx_id}", json=body | change)

    assert r.status_code == 200
    assert r.json()["id"] == tx_id
    assert r.json()[field] == expected
    assert r.json()["source"] == "manual"


async def test_an_edit_that_lowers_a_buy_below_a_later_sell_is_a_422_negative_holding(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    buy_id = await _create(client, BUY)
    await _create(client, SELL)

    r = await client.put(f"{URL}/{buy_id}", json=BUY | {"quantity": "5"})

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    body = r.json()
    assert body["type"] == "negative-holding"
    assert (body["held"], body["requested"], body["trade_date"]) == (
        "5.000000",
        "10.000000",
        "2026-02-10",
    )
    assert await _quantities(portfolio_engine) == ["10.000000", "10.000000"]


async def test_an_unknown_id_is_a_404_problem_for_edit_and_delete(client: AsyncClient):
    unknown = UUID(int=12345)

    put = await client.put(f"{URL}/{unknown}", json=BUY)
    delete = await client.delete(f"{URL}/{unknown}")

    for r in (put, delete):
        assert r.status_code == 404
        assert r.headers["content-type"].startswith(PROBLEM)
        assert r.json()["detail"] == "No such transaction."


async def test_an_invalid_body_on_edit_is_a_422(client: AsyncClient):
    buy_id = await _create(client, BUY)

    r = await client.put(f"{URL}/{buy_id}", json={k: v for k, v in BUY.items() if k != "price"})

    assert r.status_code == 422


@pytest.mark.parametrize("body", [BUY, DIVIDEND, SYMBOL_FEE, ACCOUNT_FEE])
async def test_a_delete_of_each_type_answers_204_and_removes_it(
    client: AsyncClient, portfolio_engine: AsyncEngine, body: dict[str, Any]
):
    tx_id = await _create(client, body)

    r = await client.delete(f"{URL}/{tx_id}")

    assert r.status_code == 204
    assert r.content == b""
    assert await _quantities(portfolio_engine) == []


async def test_a_delete_of_a_buy_a_later_sell_needs_is_a_422_negative_holding(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    buy_id = await _create(client, BUY)
    await _create(client, SELL)

    r = await client.delete(f"{URL}/{buy_id}")

    assert r.status_code == 422
    assert r.json()["type"] == "negative-holding"
    assert len(await _quantities(portfolio_engine)) == 2


async def test_edit_and_delete_write_their_events_in_the_same_transaction(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    buy_id = await _create(client, BUY)
    await client.put(f"{URL}/{buy_id}", json=BUY | {"quantity": "12", "trade_date": "2026-01-11"})
    await client.delete(f"{URL}/{buy_id}")

    async with portfolio_engine.connect() as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT event_type, payload FROM portfolio.outbox"
                    " ORDER BY occurred_at, event_id"
                )
            )
        ).all()
    assert [r.event_type for r in rows] == [
        "portfolio.TransactionRecorded",
        "portfolio.TransactionEdited",
        "portfolio.TransactionDeleted",
    ]
    edited, deleted = rows[1].payload, rows[2].payload
    assert (edited["before"]["quantity"], edited["before"]["trade_date"]) == (
        "10.000000",
        "2026-01-10",
    )
    assert (edited["after"]["quantity"], edited["after"]["trade_date"]) == (
        "12.000000",
        "2026-01-11",
    )
    assert deleted["transaction"]["transaction_id"] == buy_id
    assert deleted["transaction"]["quantity"] == "12.000000"


async def test_a_refused_edit_or_delete_leaves_no_event(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    buy_id = await _create(client, BUY)
    await _create(client, SELL)

    await client.put(f"{URL}/{buy_id}", json=BUY | {"quantity": "5"})
    await client.delete(f"{URL}/{buy_id}")

    async with portfolio_engine.connect() as conn:
        count = await conn.scalar(text("SELECT count(*) FROM portfolio.outbox"))
    assert count == 2


@pytest.mark.parametrize("verb", ["put", "delete"])
async def test_two_requests_loading_the_same_ledger_one_wins_and_the_other_gets_409(
    client: AsyncClient,
    migrated_app: FastAPI,
    portfolio_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
    verb: str,
):
    buy_id = await _create(client, BUY)
    barrier = asyncio.Barrier(2)
    real_get = SqlLedgerRepository.get

    async def get_then_wait(self: SqlLedgerRepository, symbol_id: SymbolId | None):
        ledger = await real_get(self, symbol_id)
        await asyncio.wait_for(barrier.wait(), timeout=10)
        return ledger

    monkeypatch.setattr(SqlLedgerRepository, "get", get_then_wait)

    def call() -> Coroutine[Any, Any, Response]:
        if verb == "put":
            return client.put(f"{URL}/{buy_id}", json=BUY | {"quantity": "11"})
        return client.delete(f"{URL}/{buy_id}")

    first, second = await asyncio.gather(call(), call())

    ok = 200 if verb == "put" else 204
    assert sorted([first.status_code, second.status_code]) == [ok, 409]
    loser = first if first.status_code == 409 else second
    assert loser.headers["content-type"].startswith(PROBLEM)


async def test_the_endpoints_need_a_session(migrated_app: FastAPI):
    from httpx import ASGITransport

    async with AsyncClient(
        transport=ASGITransport(app=migrated_app), base_url="https://test"
    ) as anonymous:
        unknown = UUID(int=1)
        assert (await anonymous.put(f"{URL}/{unknown}", json=BUY)).status_code == 401
        assert (await anonymous.delete(f"{URL}/{unknown}")).status_code == 401


async def _quantities(engine: AsyncEngine) -> list[str]:
    async with engine.connect() as conn:
        rows = await conn.execute(
            text("SELECT quantity FROM portfolio.transaction ORDER BY recorded_seq")
        )
        return [str(r.quantity) for r in rows]


@pytest.mark.parametrize("change", [{"type": "sell"}, {"symbol_id": str(OTHER_SYMBOL.value)}])
async def test_changing_type_or_symbol_is_a_validation_problem_on_the_body(
    client: AsyncClient, change: dict[str, Any]
):
    buy_id = await _create(client, BUY)

    r = await client.put(f"{URL}/{buy_id}", json=BUY | change)

    assert r.status_code == 422
    errors = r.json()["errors"]
    assert [e["loc"] for e in errors] == [["body"]]
    assert errors[0]["type"] == "invalid_transaction"
    assert "delete" in errors[0]["msg"]


async def test_an_edit_value_that_rounds_to_zero_is_a_validation_problem_on_its_field(
    client: AsyncClient,
):
    buy_id = await _create(client, BUY)

    r = await client.put(f"{URL}/{buy_id}", json=BUY | {"quantity": "0.0000001"})

    assert r.status_code == 422
    assert [e["loc"] for e in r.json()["errors"]] == [["body", "quantity"]]


async def test_an_edit_keeps_the_time_the_transaction_was_recorded(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    tx_id = await _create(client, BUY)
    async with portfolio_engine.begin() as conn:
        await conn.execute(
            text(
                "UPDATE portfolio.transaction SET recorded_at = '2020-01-02T03:04:05+00'"
                " WHERE id = CAST(:id AS uuid)"
            ),
            {"id": tx_id},
        )

    r = await client.put(f"{URL}/{tx_id}", json=BUY | {"quantity": "11"})

    assert r.status_code == 200
    async with portfolio_engine.connect() as conn:
        recorded = (
            await conn.execute(text("SELECT recorded_at::text FROM portfolio.transaction"))
        ).scalar()
    assert recorded == "2020-01-02 03:04:05+00"
