"""Removing a Symbol that has Transactions, on real Postgres with both modules (HTTP seam)."""

from collections.abc import AsyncIterator

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from tests.marketdata.fakes import FAKE_ISIN
from tests.support.events import clear_event_tables

PROBLEM = "application/problem+json"
FAKE_DE = {"isin": FAKE_ISIN, "exchange": "XETR", "ticker": "FAKE.DE"}
REFUSAL = "This symbol has transactions and can't be removed"


@pytest.fixture
async def client(symbols_client: AsyncClient, migrated_url: str) -> AsyncIterator[AsyncClient]:
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE portfolio.ledger, portfolio.transaction, portfolio.outbox,"
                " portfolio.outbox_delivery"
            )
        )
    yield symbols_client
    await clear_event_tables(eng)
    await eng.dispose()


async def _buy(client: AsyncClient, symbol_id: str) -> str:
    r = await client.post(
        "/api/v1/transactions",
        json={
            "type": "buy",
            "trade_date": "2026-01-10",
            "symbol_id": symbol_id,
            "quantity": "10",
            "price": "100",
            "fees": "2",
        },
    )
    assert r.status_code == 201
    return r.json()["id"]


async def test_a_symbol_with_a_transaction_cannot_be_removed_until_it_is_deleted(
    client: AsyncClient,
):
    symbol_id = (await client.post("/api/v1/symbols", json=FAKE_DE)).json()["id"]
    transaction_id = await _buy(client, symbol_id)

    refused = await client.delete(f"/api/v1/symbols/{symbol_id}")

    assert refused.status_code == 409
    assert refused.headers["content-type"].startswith(PROBLEM)
    assert refused.json()["detail"] == REFUSAL
    assert (await client.get(f"/api/v1/symbols/{symbol_id}")).status_code == 200

    assert (await client.delete(f"/api/v1/transactions/{transaction_id}")).status_code == 204
    assert (await client.delete(f"/api/v1/symbols/{symbol_id}")).status_code == 204
    assert (await client.get(f"/api/v1/symbols/{symbol_id}")).status_code == 404


async def test_a_symbol_without_transactions_is_removed(client: AsyncClient):
    symbol_id = (await client.post("/api/v1/symbols", json=FAKE_DE)).json()["id"]

    assert (await client.delete(f"/api/v1/symbols/{symbol_id}")).status_code == 204
