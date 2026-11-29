"""GET /holdings and GET /holdings/{symbolId} on real Postgres (HTTP seam), N+1 detector on."""

from collections.abc import Generator, Mapping, Sequence
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.marketdata.adapters.inbound.api import SqlMarketdataApi
from app.marketdata.application.api import LatestPrice, SymbolSummary
from app.platform.clock import FixedClock
from app.shared_kernel import SymbolId
from tests.portfolio.builders import OTHER_SYMBOL, SYMBOL
from tests.portfolio.conftest import add_tracked_symbol
from tests.portfolio.fakes import FAKE_ISIN

URL = "/api/v1/holdings"
SYMBOL_ID = str(SYMBOL.value)
OTHER_ID = str(OTHER_SYMBOL.value)
AS_OF = datetime(2026, 11, 20, 16, 30, tzinfo=UTC)
OLDER = datetime(2026, 11, 20, 9, 0, tzinfo=UTC)
NOW = AS_OF + timedelta(minutes=12)


class CountingMarketdata:
    """The real marketdata interface at a fixed clock, counting the two batch calls."""

    def __init__(self, inner: SqlMarketdataApi) -> None:
        self._inner = inner
        self.latest_calls = 0
        self.summary_calls = 0

    async def latest_prices(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, LatestPrice]:
        self.latest_calls += 1
        return await self._inner.latest_prices(symbol_ids)

    async def symbol_summaries(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, SymbolSummary]:
        self.summary_calls += 1
        return await self._inner.symbol_summaries(symbol_ids)


@pytest.fixture
def marketdata(migrated_app: FastAPI) -> CountingMarketdata:
    counting = CountingMarketdata(
        SqlMarketdataApi(migrated_app.state.session_factory, FixedClock(NOW))
    )
    migrated_app.state.marketdata_api = counting
    return counting


@pytest.fixture
async def client(
    portfolio_engine: AsyncEngine, logged_in_client: AsyncClient, marketdata: CountingMarketdata
) -> AsyncClient:
    async with portfolio_engine.begin() as conn:
        await conn.execute(text("TRUNCATE marketdata.quote, marketdata.price_daily"))
    await add_tracked_symbol(portfolio_engine)
    await add_tracked_symbol(portfolio_engine, OTHER_SYMBOL)
    return logged_in_client


async def _quote(engine: AsyncEngine, symbol_id: str, price: str, as_of: datetime) -> None:
    """A stored Quote straight into marketdata's table (test side: no code under test)."""
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO marketdata.quote (symbol_id, price, as_of, fetched_at)"
                " VALUES (:s, :p, :a, :a)"
            ),
            {"s": UUID(symbol_id), "p": price, "a": as_of},
        )


async def _post(client: AsyncClient, body: dict[str, Any]) -> str:
    r = await client.post("/api/v1/transactions", json=body)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _trade(kind: str, day: str, quantity: str, price: str, fees: str, symbol_id: str = SYMBOL_ID):
    return {
        "type": kind,
        "trade_date": day,
        "symbol_id": symbol_id,
        "quantity": quantity,
        "price": price,
        "fees": fees,
    }


async def _worked_example(client: AsyncClient) -> None:
    """Grill Decision 2: buy 10 @ 100 (fee 2), buy 10 @ 120 (fee 2), sell 5 @ 130 (fee 1)."""
    await _post(client, _trade("buy", "2026-01-05", "10", "100", "2"))
    await _post(client, _trade("buy", "2026-02-05", "10", "120", "2"))
    await _post(client, _trade("sell", "2026-03-05", "5", "130", "1"))


WORKED_ROW = {
    "symbol_id": SYMBOL_ID,
    "name": "Fake World Fund",
    "isin": FAKE_ISIN,
    "shares": "15.000000",
    "average_cost": "110.0000",
    "cost_basis": "1650.00",
    "current_value": "1875.00",
    "unrealized_gain": "225.00",
    "unrealized_gain_pct": "13.64",
    "realized_gain": "100.00",
    "dividends": "0.00",
    "fees_paid": "5.00",
    "price": "125.0000",
    "price_as_of": "2026-11-20T16:30:00Z",
    "data_age_seconds": 720,
}


async def test_the_worked_example_row_and_totals(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    await _worked_example(client)
    await _quote(portfolio_engine, SYMBOL_ID, "125", AS_OF)

    r = await client.get(URL)

    assert r.status_code == 200, r.text
    assert r.json() == {
        "rows": [WORKED_ROW],
        "totals": {
            "cost_basis": "1650.00",
            "current_value": "1875.00",
            "unrealized_gain": "225.00",
            "unrealized_gain_pct": "13.64",
            "realized_gain": "100.00",
            "dividends": "0.00",
            "fees_paid": "5.00",
        },
        "prices_as_of": "2026-11-20T16:30:00Z",
        "data_age_seconds": 720,
        "incomplete": False,
        "held_count": 1,
    }


async def test_two_symbols_an_account_fee_and_a_data_age_per_row(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    """Second Symbol: buy 4 @ 50.25 (fee 1.50) at €60, priced at 09:00 (7 h 42 min old).
    Totals: basis 1,851.00, value 2,115.00, unrealized 264.00 (14.26 %), fees 5 + 1.50 + 3."""
    await _worked_example(client)
    await _post(client, _trade("buy", "2026-01-05", "4", "50.25", "1.50", OTHER_ID))
    await _post(client, {"type": "fee", "trade_date": "2026-01-06", "amount": "3"})
    await _quote(portfolio_engine, SYMBOL_ID, "125", AS_OF)
    await _quote(portfolio_engine, OTHER_ID, "60", OLDER)

    body = (await client.get(URL)).json()

    rows = {row["symbol_id"]: row for row in body["rows"]}
    assert rows[SYMBOL_ID]["data_age_seconds"] == 720
    assert rows[OTHER_ID]["data_age_seconds"] == 7 * 3600 + 42 * 60
    assert rows[OTHER_ID]["price_as_of"] == "2026-11-20T09:00:00Z"
    assert rows[OTHER_ID]["current_value"] == "240.00"
    assert body["totals"] == {
        "cost_basis": "1851.00",
        "current_value": "2115.00",
        "unrealized_gain": "264.00",
        "unrealized_gain_pct": "14.26",
        "realized_gain": "100.00",
        "dividends": "0.00",
        "fees_paid": "9.50",
    }
    assert body["prices_as_of"] == "2026-11-20T09:00:00Z"
    assert body["data_age_seconds"] == 7 * 3600 + 42 * 60
    assert body["incomplete"] is False
    assert body["held_count"] == 2


async def test_a_symbol_without_a_price_is_shown_without_value_and_marks_incomplete(
    client: AsyncClient,
):
    await _post(client, _trade("buy", "2026-01-05", "4", "50.25", "1.50"))

    body = (await client.get(URL)).json()

    (row,) = body["rows"]
    assert row["current_value"] is None
    assert row["unrealized_gain"] is None
    assert row["unrealized_gain_pct"] is None
    assert row["price"] is None
    assert row["price_as_of"] is None
    assert row["data_age_seconds"] is None
    assert body["incomplete"] is True
    assert body["prices_as_of"] is None
    assert body["data_age_seconds"] is None


async def test_a_closed_position_stays_listed_with_its_realized_gain(client: AsyncClient):
    await _post(client, _trade("buy", "2026-01-05", "10", "100", "2"))
    await _post(client, _trade("sell", "2026-02-05", "10", "130", "1"))

    (row,) = (await client.get(URL)).json()["rows"]

    assert row["shares"] == "0.000000"
    assert row["current_value"] == "0.00"
    assert row["realized_gain"] == "300.00"
    assert row["unrealized_gain_pct"] is None
    assert (await client.get(URL)).json()["held_count"] == 0


async def test_an_empty_wallet(client: AsyncClient, marketdata: CountingMarketdata):
    body = (await client.get(URL)).json()

    assert body["rows"] == []
    assert body["held_count"] == 0
    assert body["incomplete"] is False
    assert marketdata.latest_calls == 0


async def test_one_holding_by_symbol(client: AsyncClient, portfolio_engine: AsyncEngine):
    await _worked_example(client)
    await _post(client, _trade("buy", "2026-01-05", "1", "10", "0", OTHER_ID))
    await _quote(portfolio_engine, SYMBOL_ID, "125", AS_OF)

    r = await client.get(f"{URL}/{SYMBOL_ID}")

    assert r.status_code == 200, r.text
    assert r.json() == WORKED_ROW


async def test_one_holding_on_a_trade_date_counts_the_shares_held_then(client: AsyncClient):
    await _worked_example(client)

    between = await client.get(f"{URL}/{SYMBOL_ID}", params={"on": "2026-02-20"})
    before_any = await client.get(f"{URL}/{SYMBOL_ID}", params={"on": "2025-12-31"})

    assert between.json()["shares"] == "20.000000"
    assert before_any.status_code == 404


async def test_leaving_out_a_buy_the_same_day_sell_needs_is_200_with_zero_shares(
    client: AsyncClient,
):
    buy_id = await _post(client, _trade("buy", "2026-01-05", "10", "100", "0"))
    await _post(client, _trade("sell", "2026-01-05", "5", "100", "0"))

    r = await client.get(f"{URL}/{SYMBOL_ID}", params={"on": "2026-01-05", "leaving_out": buy_id})

    assert r.status_code == 200, r.text
    assert r.json()["shares"] == "0.000000"


async def test_a_symbol_without_transactions_is_404(client: AsyncClient):
    r = await client.get(f"{URL}/{OTHER_ID}")

    assert r.status_code == 404
    assert r.headers["content-type"] == "application/problem+json"


async def test_the_nil_id_with_an_account_fee_is_404(client: AsyncClient):
    await _post(client, {"type": "fee", "trade_date": "2026-01-06", "amount": "3"})

    r = await client.get(f"{URL}/00000000-0000-0000-0000-000000000000")

    assert r.status_code == 404
    assert r.headers["content-type"] == "application/problem+json"


async def test_a_malformed_symbol_id_is_422(client: AsyncClient):
    assert (await client.get(f"{URL}/not-a-uuid")).status_code == 422


@contextmanager
def _counted(app: FastAPI) -> Generator[list[str]]:
    statements: list[str] = []

    def record(*args: Any) -> None:
        statements.append(args[2])

    engine = app.state.engine.sync_engine
    event.listen(engine, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", record)


async def test_holdings_run_the_same_queries_for_1_and_30_symbols(
    client: AsyncClient,
    portfolio_engine: AsyncEngine,
    migrated_app: FastAPI,
    marketdata: CountingMarketdata,
):
    await _post(client, _trade("buy", "2026-01-05", "1", "10", "0"))
    with _counted(migrated_app) as one:
        assert (await client.get(URL)).status_code == 200
    for n in range(3, 32):
        extra = str((await add_tracked_symbol(portfolio_engine, SymbolId(UUID(int=n)))).value)
        await _post(client, _trade("buy", "2026-01-05", "1", "10", "0", extra))
        await _quote(portfolio_engine, extra, "11", AS_OF)
    marketdata.latest_calls = marketdata.summary_calls = 0

    with _counted(migrated_app) as thirty:
        r = await client.get(URL)

    assert r.status_code == 200
    assert len(r.json()["rows"]) == 30
    assert len(thirty) == len(one)
    assert marketdata.latest_calls == 1
    assert marketdata.summary_calls == 1


async def test_holdings_need_a_session(migrated_app: FastAPI):
    async with AsyncClient(
        transport=ASGITransport(app=migrated_app), base_url="https://test"
    ) as anonymous:
        assert (await anonymous.get(URL)).status_code == 401
        assert (await anonymous.get(f"{URL}/{SYMBOL_ID}")).status_code == 401


async def _insert_oversold(engine: AsyncEngine) -> None:
    """Buy 5 then sell 10, straight into the table: the aggregate would refuse it."""
    async with engine.begin() as conn:
        for kind, day, quantity in (("buy", "2026-01-05", 5), ("sell", "2026-01-06", 10)):
            await conn.execute(
                text(
                    "INSERT INTO portfolio.transaction (id, ledger_key, type, trade_date,"
                    " symbol_id, quantity, price, amount, fees, source)"
                    " VALUES (gen_random_uuid(), :s, :k, :d, :s, :q, 100, :a, 0, 'manual')"
                ),
                {
                    "s": SYMBOL.value,
                    "k": kind,
                    "d": date.fromisoformat(day),
                    "q": quantity,
                    "a": quantity * 100,
                },
            )


async def test_an_oversold_stored_ledger_fails_the_list_but_not_the_what_if_read(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    await _insert_oversold(portfolio_engine)

    listed = await client.get(URL)
    what_if = await client.get(f"{URL}/{SYMBOL_ID}", params={"on": "2026-01-06"})

    assert listed.status_code == 500
    assert what_if.status_code == 200, what_if.text
    assert what_if.json()["shares"] == "0.000000"
