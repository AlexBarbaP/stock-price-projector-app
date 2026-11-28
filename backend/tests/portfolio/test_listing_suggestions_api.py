"""Listing suggestions over HTTP on real Postgres, a fake parser and a fake provider (seam c)."""

from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.marketdata.application.errors import ProviderUnavailableError
from app.marketdata.domain.listing import Listing
from app.portfolio.domain.imports import ImportFormat, ParseResult
from app.shared_kernel.currency import Currency
from tests.marketdata.fakes import FakeMarketDataProvider, listing
from tests.portfolio.conftest import add_tracked_symbol
from tests.portfolio.fakes import FakeParser
from tests.portfolio.import_builders import row, sid
from tests.support.open_transactions import OpenTransactions

URL = "/api/v1/imports"
UPLOAD = {"filename": "a.csv", "content": "FAKE rows"}
MATCHED_ISIN = "ZZTEST000004"
MISSING_ISIN = "ZZTEST000079"
NO_EUR_ISIN = "ZZTEST000012"


class CountingProvider(FakeMarketDataProvider):
    searches = 0

    async def search(self, query: str) -> list[Listing]:
        self.searches += 1
        return await super().search(query)


@pytest.fixture
def provider() -> CountingProvider:
    return CountingProvider(
        listing(isin=MISSING_ISIN, ticker="MISS.L", exchange="XLON", currency=Currency("USD")),
        listing(isin=MISSING_ISIN, ticker="MISS.DE", name="Fake Missing Fund"),
        listing(isin=NO_EUR_ISIN, ticker="NOEUR.L", exchange="XLON", currency=Currency("USD")),
    )


@pytest.fixture
async def client(
    portfolio_engine: AsyncEngine,
    migrated_app: FastAPI,
    logged_in_client: AsyncClient,
    provider: CountingProvider,
) -> AsyncClient:
    async with portfolio_engine.begin() as conn:
        await conn.execute(text("TRUNCATE portfolio.import"))
    await add_tracked_symbol(portfolio_engine, sid(1), MATCHED_ISIN, "XETR")
    rows = [row(MATCHED_ISIN, fp="a"), row(MISSING_ISIN, fp="b"), row(NO_EUR_ISIN, fp="c")]
    migrated_app.state.statement_parsers = [
        FakeParser(ImportFormat.DEGIRO_TRANSACTIONS, "FAKE", ParseResult(tuple(rows), (), ()))
    ]
    migrated_app.state.market_data_provider = provider
    return logged_in_client


async def suggestions(client: AsyncClient) -> Any:
    import_id = (await client.post(URL, json=UPLOAD)).json()["id"]
    r = await client.get(f"{URL}/{import_id}/suggestions")
    assert r.status_code == 200
    return r.json()["products"]


async def test_each_missing_product_gets_its_suggestion_or_a_reason(client: AsyncClient):
    assert await suggestions(client) == [
        {
            "key": f"{MISSING_ISIN}:XET",
            "suggestion": {
                "isin": MISSING_ISIN,
                "exchange": "XETR",
                "exchange_name": "XETRA",
                "ticker": "MISS.DE",
                "name": "Fake Missing Fund",
                "currency": "EUR",
            },
            "reason": None,
        },
        {"key": f"{NO_EUR_ISIN}:XET", "suggestion": None, "reason": "No EUR listing found on XETR"},
    ]


async def test_an_unavailable_provider_answers_a_reason_not_an_error(
    client: AsyncClient, provider: FakeMarketDataProvider
):
    provider.search_error = ProviderUnavailableError()

    found = await suggestions(client)

    assert [p["reason"] for p in found] == ["Market data is unavailable right now"] * 2
    assert all(p["suggestion"] is None for p in found)


async def test_only_the_suggestions_ask_the_provider_once_per_missing_isin(
    client: AsyncClient, provider: CountingProvider
):
    import_id = (await client.post(URL, json=UPLOAD)).json()["id"]
    assert (await client.get(f"{URL}/{import_id}")).status_code == 200
    assert provider.searches == 0

    await client.get(f"{URL}/{import_id}/suggestions")

    assert provider.searches == 2


async def test_an_unknown_import_answers_404(client: AsyncClient):
    r = await client.get(f"{URL}/00000000-0000-7000-8000-000000000999/suggestions")

    assert r.status_code == 404


class ProbingProvider(CountingProvider):
    """Records the open transactions and checked-out connections at each search."""

    def __init__(self, engine: AsyncEngine, open_transactions: OpenTransactions) -> None:
        super().__init__(listing(isin=MISSING_ISIN, ticker="MISS.DE"))
        self._engine = engine
        self._open = open_transactions
        self.held: list[int] = []

    async def search(self, query: str) -> list[Listing]:
        pool: Any = self._engine.pool
        self.held.append(pool.checkedout() + self._open.count)
        return await super().search(query)


async def test_the_provider_is_asked_with_no_transaction_open(
    client: AsyncClient,
    migrated_app: FastAPI,
    open_transactions: OpenTransactions,
):
    probe = ProbingProvider(migrated_app.state.engine, open_transactions)
    migrated_app.state.market_data_provider = probe

    await suggestions(client)

    assert probe.held
    assert set(probe.held) == {0}
