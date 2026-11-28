"""The provider is never called while a request holds a database connection (ADR 0027).

A fake provider reads the number of open ORM transactions (and the engine's checked-out
connections) when it is asked; the routes under test must have none open.
"""

from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from app.marketdata.domain.listing import Listing
from app.shared_kernel.isin import ISIN
from tests.marketdata.fakes import FAKE_ISIN, FakeMarketDataProvider, listing
from tests.support.open_transactions import OpenTransactions

FAKE_DE = {"isin": FAKE_ISIN, "exchange": "XETR", "ticker": "FAKE.DE"}


class ProbingProvider(FakeMarketDataProvider):
    """Records the connections checked out of the pool at each call."""

    def __init__(
        self, engine: AsyncEngine, open_transactions: OpenTransactions, *listings: Listing
    ) -> None:
        super().__init__(*listings)
        self._engine = engine
        self._open = open_transactions
        self.checked_out: list[int] = []

    def _probe(self) -> None:
        pool: Any = self._engine.pool
        self.checked_out.append(pool.checkedout() + self._open.count)

    async def search(self, query: str) -> list[Listing]:
        self._probe()
        return await super().search(query)

    async def resolve(self, isin: ISIN, exchange: str, ticker: str) -> Listing:
        self._probe()
        return await super().resolve(isin, exchange, ticker)


def _probe(migrated_app: FastAPI, open_transactions: OpenTransactions) -> ProbingProvider:
    probe = ProbingProvider(migrated_app.state.engine, open_transactions, listing())
    migrated_app.state.market_data_provider = probe
    return probe


async def test_adding_a_symbol_asks_the_provider_with_no_connection_held(
    symbols_client: AsyncClient, migrated_app: FastAPI, open_transactions: OpenTransactions
):
    probe = _probe(migrated_app, open_transactions)
    migrated_app.dependency_overrides.clear()

    r = await symbols_client.post("/api/v1/symbols", json=FAKE_DE)

    assert r.status_code == 201
    assert probe.checked_out == [0]


async def test_searching_symbols_asks_the_provider_with_no_connection_held(
    symbols_client: AsyncClient, migrated_app: FastAPI, open_transactions: OpenTransactions
):
    probe = _probe(migrated_app, open_transactions)
    migrated_app.dependency_overrides.clear()

    r = await symbols_client.get("/api/v1/symbols/search", params={"q": "Fake"})

    assert r.status_code == 200
    assert probe.checked_out == [0]
