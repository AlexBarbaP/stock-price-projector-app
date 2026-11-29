"""The Symbols endpoints on real Postgres with a fake provider (HTTP seam)."""

import base64
from datetime import date

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.marketdata.adapters.inbound.http import get_market_data_provider
from app.marketdata.application.errors import ProviderUnavailableError
from app.marketdata.domain.listing import Listing
from app.platform.pagination import MAX_PAGE_SIZE
from app.shared_kernel.isin import ISIN
from tests.marketdata.fakes import (
    EUR,
    FAKE_ISIN,
    OTHER_FAKE_ISIN,
    USD_FAKE_ISIN,
    FakeMarketDataProvider,
    listing,
)

PROBLEM = "application/problem+json"
FAKE_DE = {"isin": FAKE_ISIN, "exchange": "XETR", "ticker": "FAKE.DE"}
FAKE_PA = {"isin": FAKE_ISIN, "exchange": "XPAR", "ticker": "FAKE.PA"}
OTHER = {"isin": OTHER_FAKE_ISIN, "exchange": "XETR", "ticker": "OTHER.DE"}


async def test_adding_an_eur_listing_answers_201_with_the_symbol(symbols_client: AsyncClient):
    r = await symbols_client.post("/api/v1/symbols", json=FAKE_DE)

    assert r.status_code == 201
    body = r.json()
    assert r.headers["location"] == f"/api/v1/symbols/{body['id']}"
    assert body | {"id": "x"} == {
        "id": "x",
        "isin": FAKE_ISIN,
        "exchange": "XETR",
        "exchange_name": "XETRA",
        "ticker": "FAKE.DE",
        "name": "Fake World Fund",
        "currency": "EUR",
        "first_trading_date": None,
        "backfill_state": "pending",
        "backfill_finished_at": None,
        "latest_price": None,
    }


async def test_adding_a_non_eur_listing_is_a_422_problem_with_the_reason(
    symbols_client: AsyncClient,
):
    r = await symbols_client.post(
        "/api/v1/symbols",
        json={"isin": USD_FAKE_ISIN, "exchange": "XETR", "ticker": "DOLLAR.US"},
    )

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    assert r.json()["detail"] == "Only EUR listings can be added"
    assert r.json()["status"] == 422
    assert "errors" not in r.json()
    assert (await symbols_client.get("/api/v1/symbols")).json()["items"] == []


async def test_adding_the_same_listing_twice_is_a_409_problem(symbols_client: AsyncClient):
    await symbols_client.post("/api/v1/symbols", json=FAKE_DE)

    r = await symbols_client.post("/api/v1/symbols", json=FAKE_DE)

    assert r.status_code == 409
    assert r.headers["content-type"].startswith(PROBLEM)
    assert len((await symbols_client.get("/api/v1/symbols")).json()["items"]) == 1


async def test_the_same_isin_on_another_exchange_can_be_added(symbols_client: AsyncClient):
    assert (await symbols_client.post("/api/v1/symbols", json=FAKE_DE)).status_code == 201
    assert (await symbols_client.post("/api/v1/symbols", json=FAKE_PA)).status_code == 201


async def test_a_malformed_isin_is_a_422_validation_problem(symbols_client: AsyncClient):
    r = await symbols_client.post(
        "/api/v1/symbols", json={"isin": "ZZTEST000005", "exchange": "XETR", "ticker": "X"}
    )

    assert r.status_code == 422
    assert r.json()["errors"][0]["loc"] == ["body", "isin"]


async def test_a_listing_the_provider_does_not_know_is_a_502_problem(
    symbols_client: AsyncClient,
):
    r = await symbols_client.post(
        "/api/v1/symbols", json={"isin": FAKE_ISIN, "exchange": "XNYS", "ticker": "NOPE"}
    )

    assert r.status_code == 502
    assert r.headers["content-type"].startswith(PROBLEM)


async def test_a_symbol_can_be_fetched_by_id(symbols_client: AsyncClient):
    created = (await symbols_client.post("/api/v1/symbols", json=FAKE_DE)).json()

    r = await symbols_client.get(f"/api/v1/symbols/{created['id']}")

    assert r.status_code == 200
    assert r.json() == created


async def test_an_unknown_symbol_is_a_404_problem(symbols_client: AsyncClient):
    unknown = "00000000-0000-0000-0000-000000000001"

    for method in ("GET", "DELETE"):
        r = await symbols_client.request(method, f"/api/v1/symbols/{unknown}")
        assert r.status_code == 404, method
        assert r.headers["content-type"].startswith(PROBLEM), method


async def test_a_symbol_can_be_removed_and_added_again(symbols_client: AsyncClient):
    created = (await symbols_client.post("/api/v1/symbols", json=FAKE_DE)).json()

    r = await symbols_client.delete(f"/api/v1/symbols/{created['id']}")

    assert r.status_code == 204
    assert (await symbols_client.get(f"/api/v1/symbols/{created['id']}")).status_code == 404
    assert (await symbols_client.post("/api/v1/symbols", json=FAKE_DE)).status_code == 201


async def test_removing_a_symbol_records_symbol_removed_in_the_outbox(
    symbols_client: AsyncClient, marketdata_engine: AsyncEngine
):
    created = (await symbols_client.post("/api/v1/symbols", json=FAKE_DE)).json()
    await symbols_client.delete(f"/api/v1/symbols/{created['id']}")

    async with marketdata_engine.connect() as conn:
        types = (
            (
                await conn.execute(
                    text("SELECT event_type FROM marketdata.outbox ORDER BY occurred_at")
                )
            )
            .scalars()
            .all()
        )
    assert types == ["marketdata.SymbolAdded", "marketdata.SymbolRemoved"]


async def test_the_list_is_cursor_paginated_by_name_then_id(
    symbols_client: AsyncClient,
):
    for body in (FAKE_DE, FAKE_PA, OTHER):
        await symbols_client.post("/api/v1/symbols", json=body)

    first = (await symbols_client.get("/api/v1/symbols", params={"limit": 2})).json()
    second = (
        await symbols_client.get(
            "/api/v1/symbols", params={"limit": 2, "cursor": first["next_cursor"]}
        )
    ).json()

    assert [s["ticker"] for s in first["items"]] == ["FAKE.DE", "FAKE.PA"]
    assert first["next_cursor"] is not None
    assert [s["ticker"] for s in second["items"]] == ["OTHER.DE"]
    assert second["next_cursor"] is None


async def test_the_list_is_sorted_by_name_ignoring_case_across_pages(
    symbols_client: AsyncClient, migrated_app: FastAPI
):
    names = ["steady fund", "World Fund", "Growth Fund", "alpha Fund", "Beta Fund"]
    items = [
        listing(isin=FAKE_ISIN, exchange="XETR", ticker=f"N{n}.DE", name=name)
        for n, name in enumerate(names)
    ]
    migrated_app.dependency_overrides[get_market_data_provider] = lambda: FakeMarketDataProvider(
        *items
    )
    for item in items:
        body = {"isin": FAKE_ISIN, "exchange": item.exchange, "ticker": item.ticker}
        await symbols_client.post("/api/v1/symbols", json=body)

    seen: list[str] = []
    cursor: str | None = None
    while True:
        params: dict[str, str | int] = {"limit": 2}
        if cursor:
            params["cursor"] = cursor
        page = (await symbols_client.get("/api/v1/symbols", params=params)).json()
        seen += [s["name"] for s in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            break

    assert seen == ["alpha Fund", "Beta Fund", "Growth Fund", "steady fund", "World Fund"]


async def test_symbols_with_equal_names_are_not_skipped_or_repeated_across_a_page_boundary(
    symbols_client: AsyncClient, migrated_app: FastAPI
):
    items = [
        listing(isin=FAKE_ISIN, exchange="XETR", ticker=f"T{n}.DE", name="Same Fund")
        for n in range(3)
    ]
    migrated_app.dependency_overrides[get_market_data_provider] = lambda: FakeMarketDataProvider(
        *items
    )
    for item in items:
        body = {"isin": FAKE_ISIN, "exchange": item.exchange, "ticker": item.ticker}
        await symbols_client.post("/api/v1/symbols", json=body)

    seen: list[str] = []
    cursor: str | None = None
    for _ in range(len(items) + 2):  # a cursor that does not advance fails, not hangs
        params: dict[str, str | int] = {"limit": 1}
        if cursor:
            params["cursor"] = cursor
        page = (await symbols_client.get("/api/v1/symbols", params=params)).json()
        seen += [s["ticker"] for s in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            break
    else:
        pytest.fail("the cursor never ended")

    assert sorted(seen) == ["T0.DE", "T1.DE", "T2.DE"]


async def test_a_symbol_added_with_a_first_trading_date_hint_shows_it_while_pending(
    symbols_client: AsyncClient, migrated_app: FastAPI
):
    hinted = Listing(ISIN(FAKE_ISIN), "XETR", "FAKE.DE", "Fake World Fund", EUR, date(2010, 5, 3))
    migrated_app.dependency_overrides[get_market_data_provider] = lambda: FakeMarketDataProvider(
        hinted
    )

    r = await symbols_client.post("/api/v1/symbols", json=FAKE_DE)

    assert r.json()["backfill_state"] == "pending"
    assert r.json()["first_trading_date"] == "2010-05-03"


async def test_the_page_size_is_capped_and_a_bad_cursor_is_a_422(symbols_client: AsyncClient):
    too_big = await symbols_client.get("/api/v1/symbols", params={"limit": MAX_PAGE_SIZE + 1})
    bad_cursor = await symbols_client.get("/api/v1/symbols", params={"cursor": "not-a-cursor"})

    assert too_big.status_code == 422
    assert bad_cursor.status_code == 422
    assert bad_cursor.json()["errors"][0]["loc"] == ["query", "cursor"]


def _cursor(raw: str) -> str:
    return base64.urlsafe_b64encode(raw.encode()).decode()


@pytest.mark.parametrize(
    "cursor",
    [
        _cursor('{"n": "a", "i": 123}'),
        _cursor('{"n": "a", "i": ["x"]}'),
        _cursor('{"n": "a\\u0000b", "i": "018f0000-0000-7000-8000-000000000000"}'),
        _cursor('{"n": "a\\ud800b", "i": "018f0000-0000-7000-8000-000000000000"}'),
        _cursor("[1, 2]"),
        _cursor("{not json"),
        _cursor('{"n": 5, "i": "018f0000-0000-7000-8000-000000000000"}'),
    ],
)
async def test_a_malformed_cursor_is_a_422_problem_never_a_500(
    symbols_client: AsyncClient, cursor: str
):
    r = await symbols_client.get("/api/v1/symbols", params={"cursor": cursor})

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    assert r.json()["errors"][0]["loc"] == ["query", "cursor"]


async def test_listing_runs_a_constant_number_of_queries(symbols_client: AsyncClient):
    # The N+1 detector fails the request when one query shape repeats more than 3 times.
    for body in (FAKE_DE, FAKE_PA, OTHER):
        await symbols_client.post("/api/v1/symbols", json=body)
    for _ in range(5):
        await symbols_client.post("/api/v1/symbols", json=OTHER)  # refused duplicates

    r = await symbols_client.get("/api/v1/symbols", params={"limit": MAX_PAGE_SIZE})

    assert r.status_code == 200
    assert len(r.json()["items"]) == 3


async def test_a_query_shorter_than_two_characters_is_a_422_problem(symbols_client: AsyncClient):
    r = await symbols_client.get("/api/v1/symbols/search", params={"q": "a"})

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    assert r.json()["errors"][0]["loc"] == ["query", "q"]


async def test_search_returns_the_listing_shape_with_the_eur_rule(symbols_client: AsyncClient):
    r = await symbols_client.get("/api/v1/symbols/search", params={"q": "dollar"})

    assert r.status_code == 200
    assert r.json() == [
        {
            "isin": USD_FAKE_ISIN,
            "exchange": "XETR",
            "exchange_name": "XETRA",
            "ticker": "DOLLAR.US",
            "name": "Dollar Fund",
            "currency": "USD",
            "can_add": False,
            "reason": "Only EUR listings can be added",
            "symbol_id": None,
        }
    ]


async def test_search_marks_added_listings_with_one_lookup_for_any_result_count(
    symbols_client: AsyncClient, migrated_app: FastAPI
):
    # Six matches: a lookup per result would repeat one query shape more than the detector allows.
    exchanges = ("XETR", "XPAR", "XAMS", "XMIL", "XBRU", "XMAD")
    wide = [
        listing(exchange=ex, ticker=f"WIDE{n}.X", name="Wide Fund")
        for n, ex in enumerate(exchanges)
    ]
    migrated_app.dependency_overrides[get_market_data_provider] = lambda: FakeMarketDataProvider(
        *wide
    )
    added_ids: dict[str, str] = {}
    for item in wide[:2]:
        body = {"isin": FAKE_ISIN, "exchange": item.exchange, "ticker": item.ticker}
        added_ids[item.ticker] = (await symbols_client.post("/api/v1/symbols", json=body)).json()[
            "id"
        ]

    r = await symbols_client.get("/api/v1/symbols/search", params={"q": "wide"})

    assert r.status_code == 200
    by_ticker = {item["ticker"]: item for item in r.json()}
    assert len(by_ticker) == 6
    for ticker, item in by_ticker.items():
        assert item["symbol_id"] == added_ids.get(ticker)
        assert item["can_add"] is (ticker not in added_ids)


async def test_a_provider_failure_on_search_is_a_503_problem(
    symbols_client: AsyncClient, provider: FakeMarketDataProvider
):
    provider.search_error = ProviderUnavailableError("down")

    r = await symbols_client.get("/api/v1/symbols/search", params={"q": "fake"})

    assert r.status_code == 503
    assert r.headers["content-type"].startswith(PROBLEM)


async def _symbol_with_prices(client: AsyncClient, engine: AsyncEngine) -> str:
    symbol_id = (await client.post("/api/v1/symbols", json=FAKE_DE)).json()["id"]
    async with engine.begin() as conn:
        await conn.execute(
            text("UPDATE marketdata.symbol SET first_trading_date = '2010-05-03' WHERE id = :id"),
            {"id": symbol_id},
        )
        await conn.execute(
            text(
                "INSERT INTO marketdata.price_daily (symbol_id, day, adjusted_close) VALUES"
                " (:id, '2010-05-03', 10.0000), (:id, '2010-05-04', 10.5000),"
                " (:id, '2020-01-02', 20.1234)"
            ),
            {"id": symbol_id},
        )
    return symbol_id


async def test_prices_are_two_parallel_arrays_bounded_by_the_range(
    symbols_client: AsyncClient, marketdata_engine: AsyncEngine
):
    symbol_id = await _symbol_with_prices(symbols_client, marketdata_engine)

    everything = await symbols_client.get(f"/api/v1/symbols/{symbol_id}/prices")
    bounded = await symbols_client.get(
        f"/api/v1/symbols/{symbol_id}/prices", params={"from": "2010-05-04", "to": "2019-12-31"}
    )

    assert everything.status_code == 200
    assert everything.json() == {
        "dates": ["2010-05-03", "2010-05-04", "2020-01-02"],
        "closes": ["10.0000", "10.5000", "20.1234"],
    }
    assert bounded.json() == {"dates": ["2010-05-04"], "closes": ["10.5000"]}


async def test_prices_with_from_after_to_are_a_422_problem(
    symbols_client: AsyncClient, marketdata_engine: AsyncEngine
):
    symbol_id = await _symbol_with_prices(symbols_client, marketdata_engine)

    r = await symbols_client.get(
        f"/api/v1/symbols/{symbol_id}/prices", params={"from": "2020-01-02", "to": "2010-05-03"}
    )

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    assert r.json()["errors"][0]["loc"] == ["query", "from"]


async def test_prices_of_an_unknown_symbol_are_a_404_problem(symbols_client: AsyncClient):
    r = await symbols_client.get("/api/v1/symbols/00000000-0000-0000-0000-000000000009/prices")

    assert r.status_code == 404
    assert r.headers["content-type"].startswith(PROBLEM)


async def test_removing_a_symbol_deletes_its_prices(
    symbols_client: AsyncClient, marketdata_engine: AsyncEngine
):
    symbol_id = await _symbol_with_prices(symbols_client, marketdata_engine)

    assert (await symbols_client.delete(f"/api/v1/symbols/{symbol_id}")).status_code == 204

    async with marketdata_engine.connect() as conn:
        remaining = (
            await conn.execute(text("SELECT count(*) FROM marketdata.price_daily"))
        ).scalar_one()
    assert remaining == 0
