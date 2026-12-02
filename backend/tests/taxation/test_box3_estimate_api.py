"""GET /api/v1/box3/estimates/{year} on real Postgres (spec 07, seam e).

Holdings reach Taxation's projection through its event handlers, closes sit in Market Data's
table and are read through its published interface. The N+1 detector is on per request.
"""

from collections.abc import AsyncIterator, Mapping, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import cast
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.marketdata.adapters.inbound.api import SqlMarketdataApi
from app.marketdata.application.api import PriceSeries, SymbolSummary
from app.platform.clock import FixedClock
from app.portfolio.application.api import (
    ImportedTransaction,
    TransactionsImported,
    TransactionType,
)
from app.portfolio.domain.transaction import TransactionSource
from app.shared_kernel import DateRange, SymbolId
from app.taxation.adapters.inbound.http import Box3EstimateResponse
from tests.taxation.support import (
    deleted,
    edited,
    event_id,
    feed,
    recorded,
    snapshot,
)

URL = "/api/v1/box3/estimates"
NOW = datetime(2026, 11, 25, 9, 0, tzinfo=UTC)
VWCE = UUID(int=1001)
AGGH = UUID(int=1002)
RATES = {
    "deemed_return": "0.0604",
    "allowance_per_person": "57000",
    "rate": "0.36",
    "fiscal_partner": False,
}


class CountingMarketdata:
    """The real marketdata interface, counting the batch close-series reads."""

    def __init__(self, inner: SqlMarketdataApi) -> None:
        self._inner = inner
        self.series_calls = 0
        self.summary_calls = 0

    async def symbol_summaries(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, SymbolSummary]:
        self.summary_calls += 1
        return await self._inner.symbol_summaries(symbol_ids)

    async def quoted_close_series_batch(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, PriceSeries]:
        self.series_calls += 1
        return await self._inner.quoted_close_series_batch(symbol_ids, period)


@pytest.fixture
async def engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(migrated_url)
    await _clear(eng)
    yield eng
    await _clear(eng)  # other suites assume no stored prices
    await eng.dispose()


async def _clear(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE taxation.holding_movement, taxation.box3_rates, marketdata.price_daily,"
                " marketdata.symbol"
            )
        )


@pytest.fixture
def marketdata(migrated_app: FastAPI) -> CountingMarketdata:
    counting = CountingMarketdata(
        SqlMarketdataApi(migrated_app.state.session_factory, FixedClock(NOW))
    )
    migrated_app.state.marketdata_api = counting
    return counting


@pytest.fixture
async def client(
    engine: AsyncEngine,
    logged_in_client: AsyncClient,
    marketdata: CountingMarketdata,
    migrated_app: FastAPI,
) -> AsyncClient:
    migrated_app.state.clock = FixedClock(NOW)
    return logged_in_client


async def _closes(
    engine: AsyncEngine,
    symbol_id: UUID,
    closes: Mapping[date, str],
    *,
    adjusted: Mapping[date, str] | None = None,
) -> None:
    """Stored Quoted closes straight into marketdata's table (test side: no code under test).
    The adjusted close equals the quoted one unless `adjusted` gives another for the day."""
    adjusted = adjusted or {}
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO marketdata.price_daily (symbol_id, day, adjusted_close, quoted_close)"
                " VALUES (:s, :d, :a, :c)"
            ),
            [{"s": symbol_id, "d": d, "a": adjusted.get(d, c), "c": c} for d, c in closes.items()],
        )


async def _adjusted_only(engine: AsyncEngine, symbol_id: UUID, day: date, close: str) -> None:
    """A day with an Adjusted close and no Quoted close."""
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO marketdata.price_daily (symbol_id, day, adjusted_close)"
                " VALUES (:s, :d, :c)"
            ),
            {"s": symbol_id, "d": day, "c": close},
        )


async def _symbol(
    engine: AsyncEngine,
    symbol_id: UUID,
    isin: str,
    ticker: str,
    name: str,
    currency: str = "EUR",
) -> None:
    """A Symbol straight into marketdata's table (test side: no code under test)."""
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO marketdata.symbol (id, isin, exchange, ticker, name, currency,"
                " backfill_state) VALUES (:id, :isin, 'XETR', :ticker, :name, :currency,"
                " 'complete')"
            ),
            {
                "id": symbol_id,
                "isin": isin,
                "ticker": ticker,
                "name": name,
                "currency": currency,
            },
        )


async def _estimate(client: AsyncClient, year: int = 2026) -> dict[str, object]:
    response = await client.get(f"{URL}/{year}")
    assert response.status_code == 200, response.text
    return response.json()


async def test_a_filled_estimate(
    client: AsyncClient, engine: AsyncEngine, marketdata: CountingMarketdata
):
    await feed(
        engine,
        recorded(1, snapshot(1, symbol=VWCE, quantity="1000", day=date(2025, 3, 3))),
        recorded(2, snapshot(2, symbol=AGGH, quantity="500", day=date(2025, 6, 2))),
        recorded(3, snapshot(3, symbol=AGGH, quantity="9", day=date(2026, 1, 1))),
    )
    await _symbol(engine, VWCE, "ZZTEST001002", "VWCE", "Vanguard FTSE All-World")
    await _symbol(engine, AGGH, "ZZTEST002000", "AGGH", "iShares Global Agg Bond")
    await _closes(engine, VWCE, {date(2025, 12, 30): "119.5", date(2025, 12, 31): "120"})
    await _closes(engine, AGGH, {date(2025, 12, 31): "124.8", date(2026, 1, 2): "130"})
    assert (await client.put("/api/v1/box3/rates/2026", json=RATES)).status_code == 200

    body = await _estimate(client)

    assert body == {
        "year": 2026,
        "first_year": 2025,
        "last_year": 2027,
        "is_estimate": True,
        "value_date": "2026-01-01",
        "value_on_1_january": "182400.00",
        "lines": [
            {
                "symbol_id": str(VWCE),
                "name": "Vanguard FTSE All-World",
                "ticker": "VWCE",
                "isin": "ZZTEST001002",
                "shares": "1000.000000",
                "price": "120.0000",
                "price_date": "2025-12-31",
                "value": "120000.00",
            },
            {
                "symbol_id": str(AGGH),
                "name": "iShares Global Agg Bond",
                "ticker": "AGGH",
                "isin": "ZZTEST002000",
                "shares": "500.000000",
                "price": "124.8000",
                "price_date": "2025-12-31",
                "value": "62400.00",
            },
        ],
        "rates": {
            "year": 2026,
            "deemed_return": "0.060400",
            "allowance_per_person": "57000.00",
            "rate": "0.360000",
            "fiscal_partner": False,
            "owners_allocation": "1.000000",
        },
        "household_allowance": "57000.00",
        "base": "125400.00",
        "deemed_return_amount": "7574.16",
        "household_tax": "2726.70",
        "owners_share": "2726.70",
        "no_tax_reason": None,
        "value_date_reached": True,
    }
    assert marketdata.series_calls == 1
    assert marketdata.summary_calls == 1


def test_the_estimate_has_no_default_last_year():
    # A silent 0 would read as "no year accepted"; the server always states it.
    assert Box3EstimateResponse.model_fields["last_year"].is_required()


async def test_without_movements_there_is_no_first_year(client: AsyncClient):
    assert (await _estimate(client))["first_year"] is None


async def test_a_year_without_rates_says_so(client: AsyncClient, engine: AsyncEngine):
    await feed(engine, recorded(1, snapshot(1, symbol=VWCE, quantity="10")))
    await _closes(engine, VWCE, {date(2025, 12, 31): "100"})

    body = await _estimate(client)

    assert body["value_on_1_january"] == "1000.00"
    assert body["rates"] is None
    assert body["no_tax_reason"] == "no_rates"
    assert body["household_tax"] is None
    assert body["owners_share"] is None


async def test_a_held_symbol_without_a_close_says_price_missing(
    client: AsyncClient, engine: AsyncEngine
):
    await feed(engine, recorded(1, snapshot(1, symbol=VWCE, quantity="10")))
    assert (await client.put("/api/v1/box3/rates/2026", json=RATES)).status_code == 200

    body = await _estimate(client)

    assert body["no_tax_reason"] == "price_missing"
    assert body["lines"] == [
        {
            "symbol_id": str(VWCE),
            "name": None,
            "ticker": None,
            "isin": None,
            "shares": "10.000000",
            "price": None,
            "price_date": None,
            "value": None,
        }
    ]
    assert body["household_tax"] is None


async def _price_line(client: AsyncClient) -> dict[str, object]:
    body = await _estimate(client)
    lines = cast("list[dict[str, object]]", body["lines"])
    return lines[0]


async def test_the_quoted_close_is_used_and_an_adjusted_one_that_differs_is_ignored(
    client: AsyncClient, engine: AsyncEngine
):
    await feed(engine, recorded(1, snapshot(1, symbol=VWCE, quantity="10")))
    await _closes(engine, VWCE, {date(2025, 12, 31): "100"}, adjusted={date(2025, 12, 31): "97.5"})

    line = await _price_line(client)

    assert line["price"] == "100.0000"
    assert line["value"] == "1000.00"


async def test_a_close_8_days_before_1_january_is_price_missing(
    client: AsyncClient, engine: AsyncEngine
):
    await feed(engine, recorded(1, snapshot(1, symbol=VWCE, quantity="10")))
    await _closes(engine, VWCE, {date(2025, 12, 24): "100"})
    assert (await client.put("/api/v1/box3/rates/2026", json=RATES)).status_code == 200

    body = await _estimate(client)

    assert body["no_tax_reason"] == "price_missing"
    assert (await _price_line(client))["price"] is None


async def test_a_close_7_days_before_1_january_is_used(client: AsyncClient, engine: AsyncEngine):
    await feed(engine, recorded(1, snapshot(1, symbol=VWCE, quantity="10")))
    await _closes(engine, VWCE, {date(2025, 12, 25): "100"})

    line = await _price_line(client)

    assert line["price"] == "100.0000"
    assert line["price_date"] == "2025-12-25"


async def test_an_adjusted_close_without_a_quoted_one_is_price_missing(
    client: AsyncClient, engine: AsyncEngine
):
    await feed(engine, recorded(1, snapshot(1, symbol=VWCE, quantity="10")))
    await _adjusted_only(engine, VWCE, date(2025, 12, 31), "100")

    line = await _price_line(client)

    assert line["price"] is None
    assert line["value"] is None


async def test_a_symbol_quoted_in_another_currency_is_refused(
    client: AsyncClient, engine: AsyncEngine
):
    await feed(engine, recorded(1, snapshot(1, symbol=VWCE, quantity="10")))
    await _symbol(engine, VWCE, "ZZTEST001002", "VWCE", "Vanguard FTSE All-World", "USD")
    await _closes(engine, VWCE, {date(2025, 12, 31): "100"})

    response = await client.get(f"{URL}/2026")

    assert response.status_code == 422, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["type"] == "currency-not-supported"
    assert body["symbol_id"] == str(VWCE)
    assert body["currency"] == "USD"
    assert body["detail"] == "VWCE is quoted in USD; the app handles EUR only."


async def test_next_year_says_1_january_is_not_reached_instead_of_failing(
    client: AsyncClient, engine: AsyncEngine
):
    await feed(engine, recorded(1, snapshot(1, symbol=VWCE, quantity="10")))
    assert (await client.put("/api/v1/box3/rates/2027", json=RATES)).status_code == 200

    body = await _estimate(client, 2027)

    assert body["value_date_reached"] is False
    assert body["no_tax_reason"] == "date_not_reached"
    assert body["value_date"] == "2027-01-01"
    assert body["lines"] == []
    assert body["value_on_1_january"] == "0.00"
    assert body["rates"] is not None
    assert body["household_tax"] is None
    assert body["deemed_return_amount"] is None


@pytest.mark.parametrize("year", [1999, 2028])
async def test_a_year_out_of_range_is_refused(client: AsyncClient, year: int):
    response = await client.get(f"{URL}/{year}")

    assert response.status_code == 422, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    assert ["path", "year"] in [e["loc"] for e in response.json()["errors"]]


async def test_the_estimate_follows_recorded_edited_deleted_and_imported_transactions(
    client: AsyncClient, engine: AsyncEngine
):
    await _closes(engine, VWCE, {date(2025, 12, 31): "100"})

    async def value() -> str:
        return str((await _estimate(client))["value_on_1_january"])

    first = snapshot(1, symbol=VWCE, quantity="10", day=date(2025, 5, 1))
    await feed(engine, recorded(1, first))
    assert await value() == "1000.00"

    changed = snapshot(1, symbol=VWCE, quantity="4", day=date(2025, 5, 1))
    await feed(engine, edited(2, first, changed))
    assert await value() == "400.00"

    await feed(engine, deleted(3, changed))
    assert await value() == "0.00"

    imported = TransactionsImported(
        event_id=event_id(4),
        occurred_at=NOW,
        import_id=UUID(int=9),
        source=TransactionSource.DEGIRO_IMPORT,
        transactions=(
            ImportedTransaction(
                transaction_id=UUID(int=2),
                type=TransactionType.BUY,
                symbol_id=VWCE,
                trade_date=date(2025, 8, 1),
                quantity=Decimal("3"),
            ),
        ),
    )
    await feed(engine, imported)
    assert await value() == "300.00"


async def test_many_symbols_stay_within_the_query_budget(
    client: AsyncClient, engine: AsyncEngine, marketdata: CountingMarketdata
):
    symbols = [UUID(int=2000 + i) for i in range(6)]
    await feed(
        engine,
        *(recorded(i + 1, snapshot(i + 1, symbol=s, quantity="1")) for i, s in enumerate(symbols)),
    )
    for s in symbols:
        await _closes(engine, s, {date(2025, 12, 31): "10"})
    assert (await client.put("/api/v1/box3/rates/2026", json=RATES)).status_code == 200

    body = await _estimate(client)

    assert body["value_on_1_january"] == "60.00"
    assert marketdata.series_calls == 1
    assert marketdata.summary_calls == 1


async def test_the_estimate_needs_a_session(migrated_app: FastAPI):
    async with AsyncClient(
        transport=ASGITransport(app=migrated_app), base_url="https://test"
    ) as anonymous:
        assert (await anonymous.get(f"{URL}/2026")).status_code == 401
