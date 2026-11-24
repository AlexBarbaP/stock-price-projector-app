"""GET /transactions on real Postgres (HTTP seam), N+1 detector on."""

from datetime import date
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.platform.pagination import MAX_PAGE_SIZE
from app.shared_kernel import SymbolId
from tests.portfolio.builders import OTHER_SYMBOL, SYMBOL
from tests.portfolio.conftest import add_tracked_symbol

URL = "/api/v1/transactions"
SYMBOL_ID = str(SYMBOL.value)
OTHER_ID = str(OTHER_SYMBOL.value)


def _buy(day: str, symbol_id: str = SYMBOL_ID, quantity: str = "10") -> dict[str, Any]:
    return {
        "type": "buy",
        "trade_date": day,
        "symbol_id": symbol_id,
        "quantity": quantity,
        "price": "100",
        "fees": "1",
    }


async def _post(client: AsyncClient, body: dict[str, Any]) -> str:
    r = await client.post(URL, json=body)
    assert r.status_code == 201, r.text
    return r.json()["id"]


@pytest.fixture
async def client(portfolio_engine: AsyncEngine, logged_in_client: AsyncClient) -> AsyncClient:
    await add_tracked_symbol(portfolio_engine)
    await add_tracked_symbol(portfolio_engine, OTHER_SYMBOL)
    return logged_in_client


async def _import_row(engine: AsyncEngine, day: str, reference: str) -> None:
    """An imported Transaction straight into the table (the import adapters come later)."""
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO portfolio.transaction (id, ledger_key, type, trade_date, symbol_id,"
                " quantity, price, amount, fees, source, external_reference)"
                " VALUES (gen_random_uuid(), :s, 'buy', :d, :s, 1, 50, 50, 0, 'degiro_import', :r)"
            ),
            {"s": SYMBOL.value, "d": date.fromisoformat(day), "r": reference},
        )


async def _ids(client: AsyncClient, **params: Any) -> list[str]:
    r = await client.get(URL, params=params)
    assert r.status_code == 200, r.text
    return [item["id"] for item in r.json()["items"]]


async def test_a_row_carries_its_values_and_the_symbol_name_and_ticker(client: AsyncClient):
    tx_id = await _post(client, _buy("2026-11-20", quantity="1.5"))

    r = await client.get(URL)

    assert r.status_code == 200
    assert r.json() == {
        "items": [
            {
                "id": tx_id,
                "type": "buy",
                "trade_date": "2026-11-20",
                "symbol_id": SYMBOL_ID,
                "symbol_name": "Fake World Fund",
                "ticker": f"FAKE{SYMBOL_ID[-2:]}.DE",
                "quantity": "1.500000",
                "price": "100.0000",
                "amount": "150.00",
                "fees": "1.00",
                "source": "manual",
                "external_reference": None,
            }
        ],
        "next_cursor": None,
    }


async def test_a_fee_without_a_symbol_has_no_name_or_ticker(client: AsyncClient):
    await _post(client, {"type": "fee", "trade_date": "2026-11-20", "amount": "5"})

    item = (await client.get(URL)).json()["items"][0]

    assert item["symbol_id"] is None
    assert item["symbol_name"] is None
    assert item["ticker"] is None


async def test_rows_come_newest_first(client: AsyncClient):
    a = await _post(client, _buy("2026-01-05"))
    b = await _post(client, _buy("2026-03-05"))
    c = await _post(client, _buy("2026-02-05"))

    assert await _ids(client) == [b, c, a]


async def test_the_symbol_filter(client: AsyncClient):
    a = await _post(client, _buy("2026-01-05"))
    await _post(client, _buy("2026-01-06", OTHER_ID))

    assert await _ids(client, symbol=SYMBOL_ID) == [a]


async def test_the_type_filter(client: AsyncClient):
    await _post(client, _buy("2026-01-05"))
    fee = await _post(client, {"type": "fee", "trade_date": "2026-01-06", "amount": "5"})

    assert await _ids(client, type="fee") == [fee]


async def test_the_source_filter(client: AsyncClient, portfolio_engine: AsyncEngine):
    manual = await _post(client, _buy("2026-01-05"))
    await _import_row(portfolio_engine, "2026-01-06", "ref-1")

    assert await _ids(client, source="manual") == [manual]
    assert len(await _ids(client, source="degiro_import")) == 1
    assert await _ids(client, source="ibkr_import") == []


async def test_the_date_range_is_inclusive_at_both_ends(client: AsyncClient):
    first = await _post(client, _buy("2026-01-04"))
    a = await _post(client, _buy("2026-01-05"))
    b = await _post(client, _buy("2026-01-06"))
    c = await _post(client, _buy("2026-01-07"))
    last = await _post(client, _buy("2026-01-08"))

    assert await _ids(client, **{"from": "2026-01-05", "to": "2026-01-07"}) == [c, b, a]
    assert await _ids(client, **{"from": "2026-01-07"}) == [last, c]
    assert await _ids(client, to="2026-01-05") == [a, first]


async def test_filters_combine(client: AsyncClient):
    await _post(client, _buy("2026-01-05"))
    target = await _post(client, _buy("2026-02-05"))
    await _post(client, _buy("2026-02-06", OTHER_ID))
    await _post(
        client, {"type": "fee", "trade_date": "2026-02-07", "symbol_id": SYMBOL_ID, "amount": "5"}
    )

    got = await _ids(
        client, symbol=SYMBOL_ID, type="buy", source="manual", **{"from": "2026-02-01"}
    )

    assert got == [target]


async def test_walking_every_page_returns_each_row_once_in_order(client: AsyncClient):
    # Several rows share a trade date, so the ID tie-break is what the cursor must honour.
    posted = [await _post(client, _buy(f"2026-01-{1 + i // 3:02d}")) for i in range(11)]

    walked: list[dict[str, Any]] = []
    cursor: str | None = None
    pages = 0
    while True:
        params: dict[str, Any] = {"limit": 4} | ({} if cursor is None else {"cursor": cursor})
        body = (await client.get(URL, params=params)).json()
        walked += body["items"]
        pages += 1
        cursor = body["next_cursor"]
        if cursor is None:
            break

    assert pages == 3
    assert sorted(i["id"] for i in walked) == sorted(posted)
    keys = [(i["trade_date"], i["id"]) for i in walked]
    assert keys == sorted(keys, reverse=True)


async def test_an_exact_last_page_has_no_next_cursor(client: AsyncClient):
    for i in range(4):
        await _post(client, _buy(f"2026-01-0{i + 1}"))

    body = (await client.get(URL, params={"limit": 4})).json()

    assert len(body["items"]) == 4
    assert body["next_cursor"] is None


async def test_a_limit_above_the_maximum_is_422(client: AsyncClient):
    r = await client.get(URL, params={"limit": MAX_PAGE_SIZE + 1})

    assert r.status_code == 422


async def test_a_limit_of_zero_is_422(client: AsyncClient):
    assert (await client.get(URL, params={"limit": 0})).status_code == 422


async def test_a_garbage_cursor_is_422(client: AsyncClient):
    r = await client.get(URL, params={"cursor": "not-a-cursor"})

    assert r.status_code == 422
    assert r.json()["errors"][0]["loc"] == ["query", "cursor"]


async def test_an_unknown_type_is_422(client: AsyncClient):
    assert (await client.get(URL, params={"type": "gift"})).status_code == 422


async def test_a_page_runs_a_constant_number_of_queries(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    """The detector fails the request if a shape repeats; 30 rows over four Symbols must not.

    Four Symbols, so a Symbol-name lookup per distinct Symbol would repeat past the limit.
    """
    ids = [SYMBOL_ID, OTHER_ID]
    for n in (3, 4):
        extra = SymbolId(UUID(f"00000000-0000-7000-8000-00000000000{n}"))
        await add_tracked_symbol(portfolio_engine, extra)
        ids.append(str(extra.value))
    for i in range(30):
        await _post(client, _buy("2026-01-05", ids[i % 4]))

    r = await client.get(URL, params={"limit": MAX_PAGE_SIZE})

    assert r.status_code == 200
    assert len(r.json()["items"]) == 30
    assert {item["symbol_id"] for item in r.json()["items"]} == set(ids)


async def test_listing_needs_a_session(migrated_app: FastAPI):
    async with AsyncClient(
        transport=ASGITransport(app=migrated_app), base_url="https://test"
    ) as anonymous:
        assert (await anonymous.get(URL)).status_code == 401
