"""Fixtures of the withdrawal API tests: real Postgres, fake `PortfolioApi` and `ValuationApi`,
a fixed clock, the withdrawal event dispatcher and the worked example E3."""

from collections.abc import AsyncIterator
from datetime import date
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.platform.clock import FixedClock
from app.platform.events.dispatcher import Dispatcher
from app.platform.ids import Uuid7Generator
from app.platform.settings import Settings
from app.portfolio.application.api import TransactionType
from app.withdrawal.adapters.inbound.events import subscriptions
from tests.support.events import clear_event_tables
from tests.withdrawal.fakes import (
    OCTOBER_15,
    A,
    FakeMarketdata,
    FakePortfolio,
    FakeValuation,
    Put,
    cash_flow,
    drain,
    holding,
)
from tests.withdrawal.fakes import valuation as window_valuation

_DEFAULT_SCALING = (
    "UPDATE withdrawal.withdrawal_settings SET overpriced = 1.5, on_price = 0.75, underpriced = 0"
)


@pytest.fixture
async def engine(migrated_url: str, logged_in_client: AsyncClient) -> AsyncIterator[AsyncEngine]:
    """Clean withdrawal tables and the default scaling. The one settings row survives every
    truncate, so the scaling is put back on teardown too: a settings test must not leave its
    multipliers to a later test of another directory (the daily-chain plan-month alert said
    EUR 12,000.00 instead of 9,000.00 after overpriced = 3)."""
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE withdrawal.withdrawal_year, withdrawal.plan_snapshot, "
                "withdrawal.lifetime_snapshot CASCADE"
            )
        )
        await conn.execute(text("TRUNCATE withdrawal.outbox, withdrawal.inbox CASCADE"))
        await conn.execute(text("TRUNCATE portfolio.outbox, portfolio.outbox_delivery CASCADE"))
        await conn.execute(text("TRUNCATE valuation.outbox, valuation.outbox_delivery CASCADE"))
        await conn.execute(text(_DEFAULT_SCALING))
    yield eng
    async with eng.begin() as conn:
        await conn.execute(text(_DEFAULT_SCALING))
    await clear_event_tables(eng)
    await eng.dispose()


@pytest.fixture
def portfolio(migrated_app: FastAPI) -> FakePortfolio:
    fake = FakePortfolio()
    migrated_app.state.portfolio_api = fake
    return fake


@pytest.fixture
def valuations(migrated_app: FastAPI) -> FakeValuation:
    fake = FakeValuation()
    migrated_app.state.valuation_api = fake
    return fake


@pytest.fixture
def marketdata(migrated_app: FastAPI) -> FakeMarketdata:
    """No stored closes until a test adds some: the Lifetime snapshot handler stores nothing."""
    fake = FakeMarketdata()
    migrated_app.state.marketdata_api = fake
    return fake


@pytest.fixture
def clock(migrated_app: FastAPI) -> FixedClock:
    fixed = FixedClock(OCTOBER_15)
    migrated_app.state.clock = fixed
    return fixed


@pytest.fixture
def dispatcher(
    migrated_app: FastAPI,
    portfolio: FakePortfolio,
    valuations: FakeValuation,
    marketdata: FakeMarketdata,
    clock: FixedClock,
) -> Dispatcher:
    """The withdrawal subscriptions on the fakes and the fixed clock."""
    return Dispatcher(
        migrated_app.state.session_factory,
        clock,
        Settings(db_password="test"),
        ["withdrawal", "portfolio", "valuation"],
        subscriptions(
            lambda: portfolio,
            lambda: valuations,
            lambda: marketdata,
            lambda: migrated_app.state.longevity_cache,
            Uuid7Generator(),
            lambda: None,
            migrated_app.state.compute,
        ),
    )


@pytest.fixture
def put(logged_in_client: AsyncClient, dispatcher: Dispatcher) -> Put:
    """PUT, then deliver the events it published (the plan recalculates in the handler)."""

    async def put_and_dispatch(url: str, json: dict[str, Any]) -> Response:
        r = await logged_in_client.put(url, json=json)
        await drain(dispatcher)
        return r

    return put_and_dispatch


@pytest.fixture
def e3(portfolio: FakePortfolio, valuations: FakeValuation, clock: FixedClock) -> None:
    """E3: target 12,000, 9,000 sold before October, A 1,000 shares at 50, score +60, high 50."""
    portfolio.rows = [holding(A, "1000", "50000.00")]
    portfolio.flows = [
        cash_flow(date(2026, 3, 2), TransactionType.SELL, "5000.00", A),
        cash_flow(date(2026, 6, 1), TransactionType.SELL, "4000.00", A),
        cash_flow(date(2026, 6, 1), TransactionType.BUY, "-700.00", A),
    ]
    valuations.items = {A: window_valuation(A, 60, "50.0000")}
