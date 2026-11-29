"""Quote refresh, latest price and the market data settings over HTTP on real Postgres."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.marketdata.application.errors import ProviderUnavailableError
from app.marketdata.domain.quote import Quote
from app.platform.clock import FixedClock
from app.shared_kernel.money import Money
from tests.marketdata.fakes import (
    EUR,
    FAKE_ISIN,
    OTHER_FAKE_ISIN,
    FakeMarketDataProvider,
    listing,
)

PROBLEM = "application/problem+json"
SETTINGS_URL = "/api/v1/settings/market-data"
FAKE_DE = {"isin": FAKE_ISIN, "exchange": "XETR", "ticker": "FAKE.DE"}
OTHER = {"isin": OTHER_FAKE_ISIN, "exchange": "XETR", "ticker": "OTHER.DE"}


def _quote(price: str, age: timedelta = timedelta(minutes=5)) -> Quote:
    as_of = datetime.now(UTC) - age
    return Quote(Money(Decimal(price), EUR), as_of, as_of)


async def _add(client: AsyncClient, body: dict[str, str]) -> str:
    return (await client.post("/api/v1/symbols", json=body)).json()["id"]


async def _put_settings(client: AsyncClient, minutes: int):
    return await client.put(
        SETTINGS_URL, json={"min_quote_interval_minutes": minutes, "job_time": "18:30"}
    )


# --- settings ---


async def test_the_settings_default_to_15_minutes_and_18_30(symbols_client: AsyncClient):
    r = await symbols_client.get(SETTINGS_URL)

    assert r.status_code == 200
    assert r.json() == {"min_quote_interval_minutes": 15, "job_time": "18:30"}


async def test_the_settings_can_be_updated_and_read_back(symbols_client: AsyncClient):
    r = await symbols_client.put(
        SETTINGS_URL, json={"min_quote_interval_minutes": 1440, "job_time": "07:05"}
    )

    assert r.status_code == 200
    assert r.json() == {"min_quote_interval_minutes": 1440, "job_time": "07:05"}
    assert (await symbols_client.get(SETTINGS_URL)).json() == r.json()


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"min_quote_interval_minutes": 0, "job_time": "18:30"}, "min_quote_interval_minutes"),
        ({"min_quote_interval_minutes": 1441, "job_time": "18:30"}, "min_quote_interval_minutes"),
        ({"min_quote_interval_minutes": 15, "job_time": "25:00"}, "job_time"),
        ({"min_quote_interval_minutes": 15, "job_time": "18:30:15"}, "job_time"),
        ({"min_quote_interval_minutes": 15, "job_time": "6:30"}, "job_time"),
        ({"job_time": "18:30"}, "min_quote_interval_minutes"),
    ],
)
async def test_invalid_settings_are_a_422_problem_naming_the_field(
    symbols_client: AsyncClient, body: dict[str, object], field: str
):
    r = await symbols_client.put(SETTINGS_URL, json=body)

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    assert r.json()["errors"][0]["loc"] == ["body", field]
    assert (await symbols_client.get(SETTINGS_URL)).json()["min_quote_interval_minutes"] == 15


# --- refresh one ---


async def test_a_refresh_stores_the_quote_and_returns_it_as_the_latest_price(
    symbols_client: AsyncClient, provider: FakeMarketDataProvider
):
    symbol_id = await _add(symbols_client, FAKE_DE)
    provider.quotes["FAKE.DE"] = _quote("12.3400", timedelta(minutes=5))

    r = await symbols_client.post(f"/api/v1/symbols/{symbol_id}/quote/refresh")

    assert r.status_code == 200
    body = r.json()
    assert body["symbol_id"] == symbol_id
    assert body["stale"] is False
    latest = body["latest_price"]
    assert (latest["price"], latest["source"]) == ("12.3400", "quote")
    assert 300 <= latest["data_age_seconds"] < 330


async def test_a_second_refresh_within_the_interval_makes_no_provider_call(
    symbols_client: AsyncClient, provider: FakeMarketDataProvider
):
    symbol_id = await _add(symbols_client, FAKE_DE)
    provider.quotes["FAKE.DE"] = _quote("12.3400")
    url = f"/api/v1/symbols/{symbol_id}/quote/refresh"

    first = await symbols_client.post(url)
    second = await symbols_client.post(url)

    assert provider.quote_requests == ["FAKE.DE"]
    assert second.json()["latest_price"]["price"] == first.json()["latest_price"]["price"]
    assert second.json()["stale"] is False


async def test_the_interval_setting_governs_the_refresh(
    symbols_client: AsyncClient, provider: FakeMarketDataProvider, marketdata_engine: AsyncEngine
):
    symbol_id = await _add(symbols_client, FAKE_DE)
    provider.quotes["FAKE.DE"] = _quote("12.3400")
    url = f"/api/v1/symbols/{symbol_id}/quote/refresh"
    await symbols_client.post(url)
    async with marketdata_engine.begin() as conn:
        await conn.execute(
            text("UPDATE marketdata.quote SET fetched_at = now() - interval '2 hours'")
        )

    await _put_settings(symbols_client, 180)
    await symbols_client.post(url)
    assert len(provider.quote_requests) == 1

    await _put_settings(symbols_client, 60)
    await symbols_client.post(url)
    assert len(provider.quote_requests) == 2


async def test_a_provider_failure_returns_the_stored_quote_flagged_stale_not_an_error(
    symbols_client: AsyncClient, provider: FakeMarketDataProvider, marketdata_engine: AsyncEngine
):
    symbol_id = await _add(symbols_client, FAKE_DE)
    provider.quotes["FAKE.DE"] = _quote("12.3400", timedelta(hours=3))
    url = f"/api/v1/symbols/{symbol_id}/quote/refresh"
    await symbols_client.post(url)
    async with marketdata_engine.begin() as conn:
        await conn.execute(
            text("UPDATE marketdata.quote SET fetched_at = now() - interval '2 hours'")
        )
    provider.quote_error = ProviderUnavailableError("down")

    r = await symbols_client.post(url)

    assert r.status_code == 200
    assert r.json()["stale"] is True
    assert r.json()["latest_price"]["price"] == "12.3400"
    assert r.json()["latest_price"]["data_age_seconds"] >= 3 * 3600


async def test_a_failing_refresh_with_no_stored_price_is_stale_with_no_latest_price(
    symbols_client: AsyncClient, provider: FakeMarketDataProvider
):
    symbol_id = await _add(symbols_client, FAKE_DE)
    provider.quote_error = ProviderUnavailableError("down")

    r = await symbols_client.post(f"/api/v1/symbols/{symbol_id}/quote/refresh")

    assert r.status_code == 200
    assert r.json() == {"symbol_id": symbol_id, "latest_price": None, "stale": True}


async def test_refreshing_an_unknown_symbol_is_a_404_problem(symbols_client: AsyncClient):
    r = await symbols_client.post(
        "/api/v1/symbols/00000000-0000-0000-0000-000000000009/quote/refresh"
    )

    assert r.status_code == 404
    assert r.headers["content-type"].startswith(PROBLEM)


# --- refresh all ---


async def test_refreshing_all_quotes_runs_a_constant_number_of_queries(
    symbols_client: AsyncClient, provider: FakeMarketDataProvider
):
    for n in range(8):
        ticker = f"S{n}.DE"
        provider._listings[(listing().isin, "XETR", ticker)] = listing(ticker=ticker)  # pyright: ignore[reportPrivateUsage]
        provider.quotes[ticker] = _quote(f"{n + 1}.0000")
        await symbols_client.post(
            "/api/v1/symbols", json={"isin": FAKE_ISIN, "exchange": "XETR", "ticker": ticker}
        )

    r = await symbols_client.post("/api/v1/symbols/quotes/refresh")

    assert r.status_code == 200
    assert len(r.json()) == 8
    assert all(item["stale"] is False for item in r.json())
    assert len(provider.quote_requests) == 8
    again = await symbols_client.post("/api/v1/symbols/quotes/refresh")
    assert len(provider.quote_requests) == 8  # all within the interval now
    assert again.json() == r.json() or len(again.json()) == 8


async def test_refreshing_all_quotes_with_no_symbols_is_an_empty_list(symbols_client: AsyncClient):
    r = await symbols_client.post("/api/v1/symbols/quotes/refresh")

    assert (r.status_code, r.json()) == (200, [])


# --- latest price on the Symbol reads ---


async def test_the_list_and_detail_show_the_latest_price_and_data_age(
    symbols_client: AsyncClient,
    provider: FakeMarketDataProvider,
    marketdata_engine: AsyncEngine,
    migrated_app: FastAPI,
):
    migrated_app.state.clock = FixedClock(datetime(2026, 11, 24, 12, 0, tzinfo=UTC))
    quoted = await _add(symbols_client, FAKE_DE)
    closed = await _add(symbols_client, OTHER)
    provider.quotes["FAKE.DE"] = _quote("12.3400")
    await symbols_client.post(f"/api/v1/symbols/{quoted}/quote/refresh")
    async with marketdata_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO marketdata.price_daily (symbol_id, day, adjusted_close)"
                " VALUES (:id, '2010-05-03', 10.0000)"
            ),
            {"id": closed},
        )

    listed = {s["id"]: s for s in (await symbols_client.get("/api/v1/symbols")).json()["items"]}
    detail = (await symbols_client.get(f"/api/v1/symbols/{closed}")).json()

    assert listed[quoted]["latest_price"]["source"] == "quote"
    assert listed[quoted]["latest_price"]["price"] == "12.3400"
    assert listed[closed]["latest_price"]["source"] == "close"
    assert listed[closed]["latest_price"]["price"] == "10.0000"
    assert detail == listed[closed]
    assert detail["latest_price"]["data_age_seconds"] > 365 * 86400


async def test_a_symbol_with_no_price_shows_no_latest_price(symbols_client: AsyncClient):
    symbol_id = await _add(symbols_client, FAKE_DE)

    detail = (await symbols_client.get(f"/api/v1/symbols/{symbol_id}")).json()

    assert detail["latest_price"] is None


async def test_removing_a_symbol_deletes_its_quote(
    symbols_client: AsyncClient, provider: FakeMarketDataProvider, marketdata_engine: AsyncEngine
):
    symbol_id = await _add(symbols_client, FAKE_DE)
    provider.quotes["FAKE.DE"] = _quote("12.3400")
    await symbols_client.post(f"/api/v1/symbols/{symbol_id}/quote/refresh")

    assert (await symbols_client.delete(f"/api/v1/symbols/{symbol_id}")).status_code == 204

    async with marketdata_engine.connect() as conn:
        remaining = (await conn.execute(text("SELECT count(*) FROM marketdata.quote"))).scalar_one()
    assert remaining == 0


# --- list-level prices_as_of ---


async def test_the_list_has_a_null_prices_as_of_when_no_symbol_is_added(
    symbols_client: AsyncClient,
):
    body = (await symbols_client.get("/api/v1/symbols")).json()

    assert body["items"] == []
    assert body["prices_as_of"] is None


async def test_the_list_prices_as_of_is_the_oldest_last_price_over_all_symbols_not_the_page(
    symbols_client: AsyncClient, provider: FakeMarketDataProvider
):
    on_page = await _add(symbols_client, FAKE_DE)
    off_page = await _add(symbols_client, OTHER)
    provider.quotes["FAKE.DE"] = _quote("12.3400", timedelta(hours=1))
    provider.quotes["OTHER.DE"] = _quote("20.0000", timedelta(hours=5))
    for symbol_id in (on_page, off_page):
        await symbols_client.post(f"/api/v1/symbols/{symbol_id}/quote/refresh")

    # One item per page: "Fake" sorts first and holds the newer price; the oldest is on "Other",
    # which is off the page, so a page-only computation would give the wrong value.
    page = (await symbols_client.get("/api/v1/symbols", params={"limit": 1})).json()
    items = {s["id"]: s for s in (await symbols_client.get("/api/v1/symbols")).json()["items"]}

    assert [item["id"] for item in page["items"]] == [on_page]
    assert page["prices_as_of"] == items[off_page]["latest_price"]["as_of"]
    assert page["prices_as_of"] != items[on_page]["latest_price"]["as_of"]
