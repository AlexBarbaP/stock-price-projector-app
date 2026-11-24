"""`PortfolioApi.symbol_in_use` on real Postgres (published-interface seam)."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.marketdata.adapters.inbound.api import SqlMarketdataApi
from app.platform.clock import SystemClock
from app.platform.ids import Uuid7Generator
from app.portfolio.adapters.inbound.api import SqlPortfolioApi
from tests.portfolio.builders import OTHER_SYMBOL, SYMBOL
from tests.portfolio.conftest import add_tracked_symbol

URL = "/api/v1/transactions"


@pytest.fixture
async def client(portfolio_engine: AsyncEngine, logged_in_client: AsyncClient) -> AsyncClient:
    await add_tracked_symbol(portfolio_engine)
    await add_tracked_symbol(portfolio_engine, OTHER_SYMBOL)
    return logged_in_client


async def test_a_symbol_is_in_use_exactly_while_it_has_a_transaction(
    client: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
):
    clock = SystemClock()
    api = SqlPortfolioApi(
        sessions, SqlMarketdataApi(sessions, clock), clock, Uuid7Generator(), lambda: None
    )
    assert not await api.symbol_in_use(SYMBOL)

    r = await client.post(
        URL,
        json={
            "type": "buy",
            "trade_date": "2026-01-10",
            "symbol_id": str(SYMBOL.value),
            "quantity": "10",
            "price": "100",
            "fees": "0",
        },
    )
    assert r.status_code == 201

    assert await api.symbol_in_use(SYMBOL)
    assert not await api.symbol_in_use(OTHER_SYMBOL)

    assert (await client.delete(f"{URL}/{r.json()['id']}")).status_code == 204
    assert not await api.symbol_in_use(SYMBOL)
