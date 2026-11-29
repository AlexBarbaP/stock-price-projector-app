"""GET /performance on real Postgres (spec 06, seams c and d): the transaction read, the close
series and the Latest prices through the real adapters, N+1 detector on."""

from collections.abc import AsyncIterator, Generator, Mapping, Sequence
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
from app.marketdata.application.api import LatestPrice, PriceSeries, SymbolSummary
from app.platform.clock import FixedClock
from app.shared_kernel import DateRange, SymbolId
from tests.portfolio.builders import OTHER_SYMBOL, SYMBOL
from tests.portfolio.conftest import add_tracked_symbol

URL = "/api/v1/performance"
SYMBOL_ID = str(SYMBOL.value)
OTHER_ID = str(OTHER_SYMBOL.value)
NOW = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)
QUOTE_AS_OF = datetime(2026, 11, 24, 10, 30, tzinfo=UTC)


class CountingMarketdata:
    """The real marketdata interface at a fixed clock, counting the two price batch calls."""

    def __init__(self, inner: SqlMarketdataApi) -> None:
        self._inner = inner
        self.latest_calls = 0
        self.series_calls = 0

    async def latest_prices(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, LatestPrice]:
        self.latest_calls += 1
        return await self._inner.latest_prices(symbol_ids)

    async def symbol_summaries(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, SymbolSummary]:
        """Not counted: recording a Transaction checks the Symbol through it."""
        return await self._inner.symbol_summaries(symbol_ids)

    async def quoted_close_series_batch(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, PriceSeries]:
        self.series_calls += 1
        return await self._inner.quoted_close_series_batch(symbol_ids, period)


@pytest.fixture
def marketdata(migrated_app: FastAPI) -> CountingMarketdata:
    counting = CountingMarketdata(
        SqlMarketdataApi(migrated_app.state.session_factory, FixedClock(NOW))
    )
    migrated_app.state.marketdata_api = counting
    return counting


@pytest.fixture
async def client(
    portfolio_engine: AsyncEngine,
    logged_in_client: AsyncClient,
    marketdata: CountingMarketdata,
    migrated_app: FastAPI,
) -> AsyncIterator[AsyncClient]:
    await _clear_prices(portfolio_engine)
    await add_tracked_symbol(portfolio_engine)
    await add_tracked_symbol(portfolio_engine, OTHER_SYMBOL)
    # Earlier than the real clock, so the live session stays valid.
    migrated_app.state.clock = FixedClock(NOW)
    yield logged_in_client
    await _clear_prices(portfolio_engine)  # other suites assume no stored prices


async def _clear_prices(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE marketdata.quote, marketdata.price_daily"))


async def _closes(engine: AsyncEngine, symbol_id: str, closes: Mapping[date, str]) -> None:
    """Stored closes, adjusted equal to quoted, straight into marketdata's table (test side:
    no code under test)."""
    await _closes_split(engine, symbol_id, {d: (c, c) for d, c in closes.items()})


async def _closes_split(
    engine: AsyncEngine, symbol_id: str, closes: Mapping[date, tuple[str, str | None]]
) -> None:
    """Stored (adjusted close, Quoted close or None) per day."""
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO marketdata.price_daily (symbol_id, day, adjusted_close, quoted_close)"
                " VALUES (:s, :d, :a, :q)"
            ),
            [{"s": UUID(symbol_id), "d": d, "a": a, "q": q} for d, (a, q) in closes.items()],
        )


async def _quote(engine: AsyncEngine, symbol_id: str, price: str, as_of: datetime) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO marketdata.quote (symbol_id, price, as_of, fetched_at)"
                " VALUES (:s, :p, :a, :a)"
            ),
            {"s": UUID(symbol_id), "p": price, "a": as_of},
        )


async def _post(client: AsyncClient, body: dict[str, Any]) -> None:
    r = await client.post("/api/v1/transactions", json=body)
    assert r.status_code == 201, r.text


def _buy(day: str, quantity: str, price: str, fees: str, symbol_id: str = SYMBOL_ID):
    return {
        "type": "buy",
        "trade_date": day,
        "symbol_id": symbol_id,
        "quantity": quantity,
        "price": price,
        "fees": fees,
    }


def _point(
    day: str, value: str, net: str, difference: str, pct: str | None, carried: bool = False
) -> dict[str, Any]:
    return {
        "date": day,
        "value": value,
        "net_invested": net,
        "difference": difference,
        "difference_pct": pct,
        "carried_forward": carried,
    }


async def test_a_buy_over_a_weekend_with_todays_quote_and_its_data_age(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    """Buy 10 @ 100 + fee 2 on Friday; closes Fri 101, Mon 99; a quote of 98.50 today at
    10:30, 90 minutes before now. A fee and a dividend change nothing."""
    await _post(client, _buy("2026-11-20", "10", "100", "2"))
    await _post(client, {"type": "fee", "trade_date": "2026-11-21", "amount": "3"})
    await _post(
        client,
        {"type": "dividend", "trade_date": "2026-11-23", "symbol_id": SYMBOL_ID, "amount": "4"},
    )
    await _closes(
        portfolio_engine, SYMBOL_ID, {date(2026, 11, 20): "101", date(2026, 11, 23): "99"}
    )
    await _quote(portfolio_engine, SYMBOL_ID, "98.50", QUOTE_AS_OF)

    r = await client.get(URL)

    assert r.status_code == 200, r.text
    assert r.json() == {
        "points": [
            _point("2026-11-20", "1010.00", "1002.00", "8.00", "0.80"),
            _point("2026-11-21", "1010.00", "1002.00", "8.00", "0.80", carried=True),
            _point("2026-11-22", "1010.00", "1002.00", "8.00", "0.80", carried=True),
            _point("2026-11-23", "990.00", "1002.00", "-12.00", "-1.20"),
            _point("2026-11-24", "985.00", "1002.00", "-17.00", "-1.70"),
        ],
        "latest_price_date": "2026-11-24",
        "prices_as_of": "2026-11-24T10:30:00Z",
        "data_age_seconds": 90 * 60,
        "missing_prices": [],
    }


async def test_today_without_a_latest_price_is_carried_forward_from_the_last_close(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    """Buy on Monday with a close that day and no quote: Tuesday (today) uses Monday's close."""
    await _post(client, _buy("2026-11-23", "10", "100", "0"))
    await _closes(portfolio_engine, SYMBOL_ID, {date(2026, 11, 23): "101"})

    points = (await client.get(URL)).json()["points"]

    assert [p["carried_forward"] for p in points] == [False, True]
    assert points[-1]["value"] == "1010.00"


async def test_a_day_with_nothing_held_is_not_carried_forward(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    await _post(client, {"type": "fee", "trade_date": "2026-11-21", "amount": "3"})
    await _post(client, _buy("2026-11-23", "10", "100", "0"))
    await _closes(portfolio_engine, SYMBOL_ID, {date(2026, 11, 23): "101"})
    await _quote(portfolio_engine, SYMBOL_ID, "98", QUOTE_AS_OF)

    points = (await client.get(URL)).json()["points"]

    assert [p["carried_forward"] for p in points] == [False, False, False, False]


async def test_a_held_symbol_without_prices_is_listed_as_missing(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    await _post(client, _buy("2026-11-23", "1", "100", "0"))
    await _post(client, _buy("2026-11-23", "2", "10", "0", OTHER_ID))
    await _closes(portfolio_engine, SYMBOL_ID, {date(2026, 11, 23): "100"})

    body = (await client.get(URL)).json()

    # Today without a quote: the Latest price is Monday's close, carried forward.
    assert body["points"][-1] == _point(
        "2026-11-24", "100.00", "120.00", "-20.00", "-16.67", carried=True
    )
    assert body["missing_prices"] == [OTHER_ID]


async def test_a_distributing_symbols_past_value_uses_the_quoted_close_not_the_adjusted(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    """Adjusted closes sit below the quoted ones after a distribution; the past day shows the
    quoted 100, not the adjusted 95."""
    await _post(client, _buy("2026-11-23", "10", "100", "0"))
    await _closes_split(portfolio_engine, SYMBOL_ID, {date(2026, 11, 23): ("95", "100")})
    await _quote(portfolio_engine, SYMBOL_ID, "98", QUOTE_AS_OF)

    body = (await client.get(URL)).json()

    assert body["points"][0] == _point("2026-11-23", "1000.00", "1000.00", "0.00", "0.00")
    assert body["missing_prices"] == []


async def test_todays_value_still_uses_the_latest_price(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    await _post(client, _buy("2026-11-23", "10", "100", "0"))
    await _closes_split(portfolio_engine, SYMBOL_ID, {date(2026, 11, 23): ("95", "100")})
    await _quote(portfolio_engine, SYMBOL_ID, "98", QUOTE_AS_OF)

    points = (await client.get(URL)).json()["points"]

    assert points[0]["value"] == "1000.00"  # the past day: the Quoted close
    assert points[-1] == _point("2026-11-24", "980.00", "1000.00", "-20.00", "-2.00")


async def test_a_past_day_with_only_an_adjusted_close_lists_the_symbol_as_missing(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    await _post(client, _buy("2026-11-23", "10", "100", "0"))
    await _closes_split(portfolio_engine, SYMBOL_ID, {date(2026, 11, 23): ("95", None)})
    await _quote(portfolio_engine, SYMBOL_ID, "98", QUOTE_AS_OF)

    body = (await client.get(URL)).json()

    assert body["points"][0]["value"] == "0.00"
    assert body["missing_prices"] == [SYMBOL_ID]


async def test_an_empty_wallet_returns_an_empty_series(
    client: AsyncClient, marketdata: CountingMarketdata
):
    r = await client.get(URL)

    assert r.status_code == 200
    assert r.json() == {
        "points": [],
        "latest_price_date": None,
        "prices_as_of": None,
        "data_age_seconds": None,
        "missing_prices": [],
    }
    assert marketdata.latest_calls == marketdata.series_calls == 0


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


async def test_the_same_queries_for_1_and_6_symbols_over_a_long_history(
    client: AsyncClient,
    portfolio_engine: AsyncEngine,
    migrated_app: FastAPI,
    marketdata: CountingMarketdata,
):
    """One transaction query, one close-series query and one Latest-price query, whatever the
    number of Symbols or days."""
    first = date(2025, 11, 24)
    days = {first + timedelta(days=n): "10" for n in range(0, 366, 7)}
    await _post(client, _buy(first.isoformat(), "1", "10", "0"))
    await _closes(portfolio_engine, SYMBOL_ID, days)
    with _counted(migrated_app) as one:
        assert (await client.get(URL)).status_code == 200
    for n in range(3, 8):
        extra = str((await add_tracked_symbol(portfolio_engine, SymbolId(UUID(int=n)))).value)
        await _post(client, _buy(first.isoformat(), "1", "10", "0", extra))
        await _closes(portfolio_engine, extra, days)
    marketdata.latest_calls = marketdata.series_calls = 0

    with _counted(migrated_app) as six:
        r = await client.get(URL)

    assert r.status_code == 200
    assert len(r.json()["points"]) == 366
    assert r.json()["points"][-1]["value"] == "60.00"
    assert len(six) == len(one)
    assert marketdata.latest_calls == 1
    assert marketdata.series_calls == 1


async def test_performance_needs_a_session(migrated_app: FastAPI):
    async with AsyncClient(
        transport=ASGITransport(app=migrated_app), base_url="https://test"
    ) as anonymous:
        assert (await anonymous.get(URL)).status_code == 401
