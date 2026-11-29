"""Every `PortfolioApi` method through the published module only, on real Postgres.

Buys are set up through the HTTP API (the published interface has no buy). Hand-typed numbers
from Grill Decision 2: buy 10 @ 100 (fee 2), buy 10 @ 120 (fee 2), sell 5 @ 130 (fee 1).
"""

from datetime import date
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.marketdata.adapters.inbound.api import SqlMarketdataApi
from app.platform.clock import SystemClock
from app.platform.ids import Uuid7Generator
from app.portfolio.adapters.inbound.api import SqlPortfolioApi
from app.portfolio.application.api import (
    HoldingsView,
    NegativeHoldingError,
    PortfolioApi,
    RecordSell,
    TransactionRecordedResult,
    TransactionType,
)
from app.shared_kernel import DateRange
from tests.portfolio.builders import OTHER_SYMBOL, SYMBOL
from tests.portfolio.conftest import add_tracked_symbol
from tests.support.n_plus_one import query_budget

URL = "/api/v1/transactions"


@pytest.fixture
def api(sessions: async_sessionmaker[AsyncSession]) -> PortfolioApi:
    clock = SystemClock()
    return SqlPortfolioApi(
        sessions, SqlMarketdataApi(sessions, clock), clock, Uuid7Generator(), lambda: None
    )


@pytest.fixture
async def client(portfolio_engine: AsyncEngine, logged_in_client: AsyncClient) -> AsyncClient:
    await add_tracked_symbol(portfolio_engine)
    await add_tracked_symbol(portfolio_engine, OTHER_SYMBOL)
    return logged_in_client


async def _buy(client: AsyncClient, on: str, quantity: str, price: str, fees: str) -> None:
    r = await client.post(
        URL,
        json={
            "type": "buy",
            "trade_date": on,
            "symbol_id": str(SYMBOL.value),
            "quantity": quantity,
            "price": price,
            "fees": fees,
        },
    )
    assert r.status_code == 201


def _sell(quantity: str, on: date = date(2026, 3, 5), price: str = "130", fees: str = "1"):
    return RecordSell(
        symbol_id=SYMBOL,
        trade_date=on,
        quantity=Decimal(quantity),
        price=Decimal(price),
        fees=Decimal(fees),
    )


async def _worked_example(client: AsyncClient, api: PortfolioApi) -> TransactionRecordedResult:
    await _buy(client, "2026-01-05", "10", "100", "2")
    await _buy(client, "2026-02-05", "10", "120", "2")
    return await api.record_sell(_sell("5"))


async def test_record_sell_records_a_manual_sell_with_its_event(
    client: AsyncClient, api: PortfolioApi, portfolio_engine: AsyncEngine
):
    await _buy(client, "2026-01-05", "10", "100", "2")

    result = await api.record_sell(_sell("5"))

    async with portfolio_engine.connect() as conn:
        row = (
            await conn.execute(
                text("SELECT type, source, amount, fees FROM portfolio.transaction WHERE id = :i"),
                {"i": result.transaction_id},
            )
        ).one()
        events = (await conn.execute(text("SELECT event_type FROM portfolio.outbox"))).scalars()
        event_types = list(events)
    assert (row.type, row.source) == ("sell", "manual")
    assert (row.amount, row.fees) == (Decimal("650.00"), Decimal("1.00"))
    # The buy went through HTTP (one event), the sell through the API (the second).
    assert event_types == ["portfolio.TransactionRecorded"] * 2


async def test_an_oversell_raises_negative_holding_and_records_nothing(
    client: AsyncClient, api: PortfolioApi, portfolio_engine: AsyncEngine
):
    await _buy(client, "2026-01-05", "10", "100", "2")

    with pytest.raises(NegativeHoldingError):
        await api.record_sell(_sell("11"))

    async with portfolio_engine.connect() as conn:
        count = (await conn.execute(text("SELECT count(*) FROM portfolio.transaction"))).scalar()
    assert count == 1


async def test_cash_flows_of_the_worked_example(client: AsyncClient, api: PortfolioApi):
    sale = await _worked_example(client, api)

    flows = await api.cash_flows(None)

    assert [f.net_amount for f in flows] == [
        Decimal("-1002.00"),
        Decimal("-1202.00"),
        Decimal("649.00"),
    ]
    assert flows[-1].transaction_id == sale.transaction_id
    assert flows[-1].type is TransactionType.SELL
    assert flows[-1].symbol_id == SYMBOL
    assert flows[-1].quantity == Decimal("5.000000")
    assert flows[-1].price == Decimal("130")
    assert flows[0].price == Decimal("100")
    # Net invested is the sum of the signed net amounts: 1,002 + 1,202 - 649.
    assert -sum((f.net_amount for f in flows), Decimal(0)) == Decimal("1555.00")


async def test_cash_flows_for_a_period_run_one_query_and_filter_inclusively(
    client: AsyncClient, api: PortfolioApi
):
    await _worked_example(client, api)

    with query_budget() as counts:
        flows = await api.cash_flows(DateRange(date(2026, 1, 5), date(2026, 2, 5)))

    assert sum(counts.values()) == 1
    assert [f.trade_date for f in flows] == [date(2026, 1, 5), date(2026, 2, 5)]
    only_last = await api.cash_flows(DateRange(date(2026, 3, 5), date(2026, 3, 5)))
    assert [f.net_amount for f in only_last] == [Decimal("649.00")]


async def test_holdings_are_the_get_holdings_view(client: AsyncClient, api: PortfolioApi):
    await _worked_example(client, api)

    with query_budget():
        view = await api.holdings()

    assert isinstance(view, HoldingsView)
    [row] = view.rows
    assert row.symbol_id == SYMBOL
    assert row.shares == Decimal("15.000000")
    assert row.average_cost == Decimal("110.0000")
    assert row.cost_basis == Decimal("1650.00")
    assert row.realized_gain == Decimal("100.00")
    assert row.name == "Fake World Fund"
    assert view.incomplete  # no price in the test database


async def test_symbol_in_use_follows_the_transactions(client: AsyncClient, api: PortfolioApi):
    assert not await api.symbol_in_use(SYMBOL)
    await _buy(client, "2026-01-05", "10", "100", "2")
    assert await api.symbol_in_use(SYMBOL)
    assert not await api.symbol_in_use(OTHER_SYMBOL)
