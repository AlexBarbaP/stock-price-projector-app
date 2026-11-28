"""Fixtures for portfolio tests that need the migrated `portfolio` schema."""

from collections.abc import AsyncIterator

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from app.shared_kernel import SymbolId
from tests.portfolio.builders import SYMBOL
from tests.support.events import clear_event_tables


@pytest.fixture
async def portfolio_engine(
    migrated_url: str, logged_in_client: AsyncClient
) -> AsyncIterator[AsyncEngine]:
    """Engine on the migrated database; ledgers, transactions, outbox and Symbols emptied."""
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE portfolio.ledger, portfolio.transaction, portfolio.outbox,"
                " portfolio.outbox_delivery, portfolio.product_mapping, marketdata.symbol"
            )
        )
    yield eng
    await clear_event_tables(eng)  # a recorded transaction must not reach a later drain
    await eng.dispose()


async def add_tracked_symbol(
    engine: AsyncEngine,
    symbol_id: SymbolId = SYMBOL,
    isin: str = "ZZTEST000004",
    exchange: str = "XETR",
) -> SymbolId:
    """Put a Symbol straight into marketdata's table (test side: no code under test)."""
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO marketdata.symbol (id, isin, exchange, ticker, name, currency,"
                " backfill_state) VALUES (:id, :isin, :exchange, :ticker, 'Fake World Fund',"
                " 'EUR', 'complete')"
            ),
            {
                "id": symbol_id.value,
                "isin": isin,
                "exchange": exchange,
                "ticker": f"FAKE{str(symbol_id.value)[-2:]}.DE",
            },
        )
    return symbol_id


@pytest.fixture
def sessions(portfolio_engine: AsyncEngine) -> async_sessionmaker:  # type: ignore[type-arg]
    return async_sessionmaker(portfolio_engine, expire_on_commit=False)
