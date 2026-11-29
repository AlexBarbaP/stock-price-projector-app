"""GET /api/v1/valuation/labels, the published interface and the cache guard (real Postgres)."""

from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.platform.clock import FixedClock
from app.platform.database import create_session_factory
from app.ports.events import HandlerContext
from app.shared_kernel.currency import Currency
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.adapters.inbound.events import build_refresh
from app.valuation.application.api import SellWindow, ValuationApi
from app.valuation.application.simulate_gbm import GbmSimulationRequest
from app.valuation.domain.analysis_period import PeriodPreset
from tests.valuation.label_support import add_symbol_with_prices, reset

URL = "/api/v1/valuation/labels"
NOW = datetime(2026, 11, 26, 9, 0, tzinfo=UTC)


@pytest.fixture
async def engine(migrated_url: str, logged_in_client: AsyncClient) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(migrated_url)
    await reset(eng)
    yield eng
    await reset(eng)
    await eng.dispose()


async def _refresh(engine: AsyncEngine, app: FastAPI, ids: list[SymbolId]) -> None:
    async with create_session_factory(engine)() as session, session.begin():
        await build_refresh(
            HandlerContext(session, FixedClock(NOW)), app.state.marketdata_api, app.state.compute
        )(ids)


async def _five(engine: AsyncEngine, app: FastAPI) -> list[SymbolId]:
    ids = [await add_symbol_with_prices(engine, n) for n in range(5)]
    await _refresh(engine, app, ids)
    return ids


async def test_the_labels_list_is_paginated_with_names(
    logged_in_client: AsyncClient, engine: AsyncEngine, migrated_app: FastAPI
) -> None:
    ids = await _five(engine, migrated_app)

    first = (await logged_in_client.get(URL, params={"limit": 2})).json()
    second = (
        await logged_in_client.get(URL, params={"limit": 2, "cursor": first["next_cursor"]})
    ).json()
    last = (
        await logged_in_client.get(URL, params={"limit": 2, "cursor": second["next_cursor"]})
    ).json()

    seen = [i["symbol_id"] for page in (first, second, last) for i in page["items"]]
    assert seen == sorted(str(s.value) for s in ids)
    assert [len(p["items"]) for p in (first, second, last)] == [2, 2, 1]
    assert last["next_cursor"] is None
    item = first["items"][0]
    assert item["name"] == "Fake World Fund"
    assert item["period"] == "1Y"
    assert item["label"] in {"overpriced", "on_price", "underpriced"}
    assert item["last_price_date"] == "2025-12-31"
    assert -100 <= item["score"] <= 100


async def test_the_page_summarises_the_whole_board_not_just_its_page(
    logged_in_client: AsyncClient, engine: AsyncEngine, migrated_app: FastAPI
) -> None:
    ids = await _five(engine, migrated_app)
    ordered = sorted(ids, key=lambda s: str(s.value))
    async with engine.begin() as conn:
        # The oldest close and the odd period belong to the last Symbol, outside a page of two.
        await conn.execute(
            text(
                "UPDATE valuation.label_board SET last_price_date = '2025-11-03', period = '3Y' "
                "WHERE symbol_id = :i"
            ),
            {"i": ordered[-1].value},
        )

    page = (await logged_in_client.get(URL, params={"limit": 2})).json()

    assert page["oldest_last_price_date"] == "2025-11-03"
    assert page["shared_period"] is None
    assert len(page["items"]) == 2


async def test_the_summary_names_the_period_every_label_shares(
    logged_in_client: AsyncClient, engine: AsyncEngine, migrated_app: FastAPI
) -> None:
    await _five(engine, migrated_app)

    page = (await logged_in_client.get(URL, params={"limit": 2})).json()

    assert page["shared_period"] == "1Y"
    assert page["oldest_last_price_date"] == "2025-12-31"


async def test_an_empty_board_has_no_summary(
    logged_in_client: AsyncClient, engine: AsyncEngine
) -> None:
    page = (await logged_in_client.get(URL)).json()

    assert page["items"] == []
    assert (page["oldest_last_price_date"], page["shared_period"]) == (None, None)


async def test_an_invalid_cursor_and_an_oversized_limit_are_422(
    logged_in_client: AsyncClient, engine: AsyncEngine
) -> None:
    assert (await logged_in_client.get(URL, params={"cursor": "nonsense"})).status_code == 422
    assert (await logged_in_client.get(URL, params={"limit": 101})).status_code == 422


async def test_no_session_is_a_401(migrated_app: FastAPI) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=migrated_app), base_url="https://test"
    ) as anonymous:
        assert (await anonymous.get(URL)).status_code == 401


async def test_a_removed_symbol_is_not_listed(
    logged_in_client: AsyncClient, engine: AsyncEngine, migrated_app: FastAPI
) -> None:
    ids = await _five(engine, migrated_app)
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM marketdata.symbol WHERE id = :i"), {"i": ids[0].value})

    items = (await logged_in_client.get(URL)).json()["items"]

    assert {i["symbol_id"] for i in items} == {str(s.value) for s in ids[1:]}


async def test_the_published_api_serves_labels_windows_and_simulation(
    engine: AsyncEngine, migrated_app: FastAPI
) -> None:
    ids = await _five(engine, migrated_app)
    api: ValuationApi = migrated_app.state.valuation_api

    labels = await api.current_labels()
    valuations = await api.window_valuations(ids, SellWindow.months(1))
    simulation = await api.simulate_gbm(
        GbmSimulationRequest(
            daily_values=[Decimal(100 + i % 5) for i in range(30)],
            start_value=Decimal(1000),
            monthly_withdrawal=Decimal(10),
            paths=10,
            horizon_months=6,
            seed=1,
        )
    )

    assert {v.symbol_id for v in labels} == set(ids)
    assert all(
        v.period is PeriodPreset.ONE_YEAR and v.last_price_date == date(2025, 12, 31)
        for v in labels
    )
    assert set(valuations.items) == set(ids)
    assert {v.high_target.currency for v in valuations.items.values() if v.high_target} == {
        Currency("EUR")
    }
    assert len(simulation.months_paid) == 10
