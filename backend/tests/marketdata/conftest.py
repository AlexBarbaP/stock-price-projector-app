"""Fixtures for marketdata tests that need the migrated `marketdata` schema."""

from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.marketdata.adapters.inbound.http import get_market_data_provider
from tests.marketdata.fakes import (
    OTHER_FAKE_ISIN,
    USD,
    USD_FAKE_ISIN,
    FakeMarketDataProvider,
    listing,
)
from tests.support.events import clear_event_tables


@pytest.fixture
async def marketdata_engine(
    migrated_url: str, logged_in_client: AsyncClient
) -> AsyncIterator[AsyncEngine]:
    """Engine on the migrated database, symbol and outbox emptied, a session already live."""
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE marketdata.symbol, marketdata.price_daily, marketdata.quote,"
                " marketdata.quoted_fill_attempt,"
                " marketdata.market_data_settings, marketdata.job_run, marketdata.request_budget,"
                " marketdata.outbox, marketdata.outbox_delivery"
            )
        )
    yield eng
    async with eng.begin() as conn:  # the default settings again for any later test
        await conn.execute(text("TRUNCATE marketdata.market_data_settings"))
    await clear_event_tables(eng)
    await eng.dispose()


@pytest.fixture
def provider() -> FakeMarketDataProvider:
    return FakeMarketDataProvider(
        listing(),
        listing(exchange="XPAR", ticker="FAKE.PA", name="Fake World Fund (Paris)"),
        listing(isin=OTHER_FAKE_ISIN, ticker="OTHER.DE", name="Other Fake Fund"),
        listing(isin=USD_FAKE_ISIN, ticker="DOLLAR.US", currency=USD, name="Dollar Fund"),
    )


@pytest.fixture
async def symbols_client(
    marketdata_engine: AsyncEngine,
    migrated_app: FastAPI,
    logged_in_client: AsyncClient,
    provider: FakeMarketDataProvider,
) -> AsyncClient:
    """The logged-in client with the fake provider behind the HTTP adapter's dependency."""
    migrated_app.dependency_overrides[get_market_data_provider] = lambda: provider
    return logged_in_client
