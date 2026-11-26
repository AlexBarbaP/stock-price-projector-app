"""The projection and suggested-period endpoints on real Postgres (HTTP seam)."""

from collections.abc import Generator
from contextlib import contextmanager
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, text
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import AsyncEngine

from tests.marketdata.fakes import FAKE_ISIN

PROJECTION = "/api/v1/valuation/symbols/{}/projection"
SUGGESTED = "/api/v1/valuation/suggested-period"
PROBLEM = "application/problem+json"
FAKE_DE = {"isin": FAKE_ISIN, "exchange": "XETR", "ticker": "FAKE.DE"}


@contextmanager
def statements() -> Generator[list[str]]:
    """Every SQL statement run (any engine) while the block is open."""
    seen: list[str] = []

    def record(conn: Any, cursor: Any, statement: str, *args: Any) -> None:
        seen.append(statement)

    event.listen(Engine, "before_cursor_execute", record)
    try:
        yield seen
    finally:
        event.remove(Engine, "before_cursor_execute", record)


async def _symbol(client: AsyncClient) -> str:
    return (await client.post("/api/v1/symbols", json=FAKE_DE)).json()["id"]


async def symbol_with_prices(client: AsyncClient, engine: AsyncEngine) -> str:
    """Every day of 2024 and 2025 (731 closes) rising 0.1 a day with a wobble."""
    symbol_id = await _symbol(client)
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO marketdata.price_daily (symbol_id, day, adjusted_close)"
                " SELECT :id, d::date,"
                " round((100 + 0.1 * (d::date - date '2024-01-01')"
                "        + 3 * sin((d::date - date '2024-01-01') / 7.0))::numeric, 4)"
                " FROM generate_series(date '2024-01-01', date '2025-12-31', interval '1 day') d"
            ),
            {"id": symbol_id},
        )
    return symbol_id


async def test_the_projection_has_four_model_entries(
    symbols_client: AsyncClient, marketdata_engine: AsyncEngine
):
    symbol_id = await symbol_with_prices(symbols_client, marketdata_engine)

    r = await symbols_client.get(
        PROJECTION.format(symbol_id), params={"window": 1, "window_unit": "months"}
    )

    assert r.status_code == 200
    body = r.json()
    assert [m["model"] for m in body["models"]] == [
        "trend_channel",
        "monte_carlo",
        "record_high",
        "technical",
    ]
    assert body["models"][0]["targets"] is not None
    assert body["models"][1]["targets"] is not None
    assert body["models"][1]["score"] is None
    assert body["models"][1]["touch_probability"] is not None
    assert body["currency"] == "EUR"
    assert body["last_price_date"] == "2025-12-31"
    assert body["window_end"] == "2026-01-31"
    assert body["window"] == {"amount": 1, "unit": "months"}
    assert body["suggested_period"] == "1Y"
    assert body["period_preset"] == "1Y"
    assert body["period"] == {"start": "2025-01-01", "end": "2025-12-31"}
    assert len(body["history"]) == 365
    assert body["target_source"]["label"] in {"overpriced", "on_price", "underpriced"}
    assert [b["model"] for b in body["bands"]] == [
        "trend_channel",
        "monte_carlo",
        "record_high",
        "technical",
        None,
    ]


async def test_a_projection_runs_exactly_one_price_query(
    symbols_client: AsyncClient, marketdata_engine: AsyncEngine
):
    symbol_id = await symbol_with_prices(symbols_client, marketdata_engine)

    with statements() as seen:
        r = await symbols_client.get(PROJECTION.format(symbol_id))

    assert r.status_code == 200
    assert len([sql for sql in seen if "price_daily" in sql]) == 1


async def test_the_projection_carries_the_stored_label_thresholds(
    symbols_client: AsyncClient, marketdata_engine: AsyncEngine
):
    symbol_id = await symbol_with_prices(symbols_client, marketdata_engine)

    r = await symbols_client.get(
        PROJECTION.format(symbol_id), params={"window": 1, "window_unit": "months"}
    )

    assert r.json()["thresholds"] == {"lower": -33, "upper": 33}


async def test_a_custom_period_and_a_weeks_window(
    symbols_client: AsyncClient, marketdata_engine: AsyncEngine
):
    symbol_id = await symbol_with_prices(symbols_client, marketdata_engine)

    r = await symbols_client.get(
        PROJECTION.format(symbol_id),
        params={"from": "2025-06-01", "to": "2025-06-30", "window": 2, "window_unit": "weeks"},
    )

    assert r.status_code == 200
    body = r.json()
    assert body["period"] == {"start": "2025-06-01", "end": "2025-06-30"}
    assert body["period_preset"] is None
    assert body["window_end"] == "2026-01-14"


async def test_an_unknown_symbol_is_a_404_problem(symbols_client: AsyncClient):
    r = await symbols_client.get(PROJECTION.format(uuid4()))

    assert r.status_code == 404
    assert r.headers["content-type"].startswith(PROBLEM)


async def test_a_symbol_without_prices_is_a_404_problem(
    symbols_client: AsyncClient, marketdata_engine: AsyncEngine
):
    symbol_id = await _symbol(symbols_client)

    r = await symbols_client.get(PROJECTION.format(symbol_id))

    assert r.status_code == 404
    assert "no prices" in r.json()["detail"]


async def test_a_window_over_five_years_is_a_422_naming_the_window(
    symbols_client: AsyncClient, marketdata_engine: AsyncEngine
):
    symbol_id = await symbol_with_prices(symbols_client, marketdata_engine)

    r = await symbols_client.get(
        PROJECTION.format(symbol_id), params={"window": 61, "window_unit": "months"}
    )

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    assert r.json()["errors"][0]["loc"] == ["query", "window"]


# 10**400 years overflows a float in the nominal-days check before the 5-year limit applies.
@pytest.mark.parametrize("window", ["999999999999", "1" + "0" * 400])
async def test_a_huge_window_is_a_422_naming_the_window_not_a_500(
    symbols_client: AsyncClient, marketdata_engine: AsyncEngine, window: str
):
    symbol_id = await symbol_with_prices(symbols_client, marketdata_engine)
    params = {"window": window, "window_unit": "years"}

    projection = await symbols_client.get(PROJECTION.format(symbol_id), params=params)
    suggested = await symbols_client.get(SUGGESTED, params=params)

    for r in (projection, suggested):
        assert r.status_code == 422
        assert r.headers["content-type"].startswith(PROBLEM)
        assert r.json()["errors"][0]["loc"] == ["query", "window"]


async def test_a_custom_period_ending_after_the_last_price_date_is_a_422(
    symbols_client: AsyncClient, marketdata_engine: AsyncEngine
):
    symbol_id = await symbol_with_prices(symbols_client, marketdata_engine)

    r = await symbols_client.get(
        PROJECTION.format(symbol_id), params={"from": "2025-06-01", "to": "2026-01-05"}
    )

    assert r.status_code == 422
    assert r.json()["errors"][0]["loc"] == ["query", "period"]


async def test_a_preset_together_with_dates_is_a_422(
    symbols_client: AsyncClient, marketdata_engine: AsyncEngine
):
    symbol_id = await symbol_with_prices(symbols_client, marketdata_engine)

    r = await symbols_client.get(
        PROJECTION.format(symbol_id), params={"period": "1Y", "from": "2025-06-01"}
    )

    assert r.status_code == 422


async def test_three_months_suggests_three_years(symbols_client: AsyncClient):
    r = await symbols_client.get(SUGGESTED, params={"window": 3, "window_unit": "months"})

    assert r.status_code == 200
    assert r.json() == {"period": "3Y"}


async def test_the_suggested_period_rejects_a_bad_window(symbols_client: AsyncClient):
    r = await symbols_client.get(SUGGESTED, params={"window": 0, "window_unit": "weeks"})

    assert r.status_code == 422


async def test_both_endpoints_need_a_session(migrated_app: FastAPI):
    async with AsyncClient(
        transport=ASGITransport(app=migrated_app, raise_app_exceptions=False),
        base_url="https://test",
    ) as anonymous:
        projection = await anonymous.get(PROJECTION.format(uuid4()))
        suggested = await anonymous.get(SUGGESTED)

    assert projection.status_code == 401
    assert suggested.status_code == 401
    assert projection.headers["content-type"].startswith(PROBLEM)


async def test_a_live_projection_publishes_no_label_event(
    symbols_client: AsyncClient, marketdata_engine: AsyncEngine
):
    symbol_id = await symbol_with_prices(symbols_client, marketdata_engine)

    r = await symbols_client.get(
        PROJECTION.format(symbol_id), params={"window": 1, "window_unit": "months"}
    )

    assert r.status_code == 200
    async with marketdata_engine.connect() as conn:
        count = (
            await conn.execute(
                text("SELECT count(*) FROM valuation.outbox WHERE event_type = :t"),
                {"t": "valuation.ValuationLabelChanged"},
            )
        ).scalar_one()
    assert count == 0


async def test_each_model_and_the_target_source_carry_accuracy_from_one_price_query(
    symbols_client: AsyncClient, marketdata_engine: AsyncEngine
):
    symbol_id = await symbol_with_prices(symbols_client, marketdata_engine)

    with statements() as seen:
        r = await symbols_client.get(
            PROJECTION.format(symbol_id), params={"window": 1, "window_unit": "months"}
        )

    assert r.status_code == 200
    assert len([sql for sql in seen if "price_daily" in sql]) == 1
    body = r.json()
    for entry in [*body["models"], body["target_source"]]:
        accuracy = entry["accuracy"]
        assert accuracy["status"] == "measured"
        assert accuracy["reason"] is None
        assert accuracy["samples"] >= 20
        for ratio in ("hit_rate", "median_error", "median_abs_error"):
            assert len(accuracy[ratio].split(".")[1]) == 4, (ratio, accuracy[ratio])
        assert 0 <= float(accuracy["hit_rate"]) <= 1


async def test_technical_accuracy_is_not_applicable_for_a_one_year_window(
    symbols_client: AsyncClient, marketdata_engine: AsyncEngine
):
    symbol_id = await symbol_with_prices(symbols_client, marketdata_engine)

    r = await symbols_client.get(
        PROJECTION.format(symbol_id), params={"window": 1, "window_unit": "years", "period": "MAX"}
    )

    technical = r.json()["models"][3]["accuracy"]
    assert technical == {
        "status": "not_applicable",
        "hit_rate": None,
        "median_error": None,
        "median_abs_error": None,
        "samples": None,
        "reason": "No targets for windows over 3 months",
    }


async def test_a_short_period_has_not_enough_history_for_a_long_window(
    symbols_client: AsyncClient, marketdata_engine: AsyncEngine
):
    symbol_id = await symbol_with_prices(symbols_client, marketdata_engine)

    r = await symbols_client.get(
        PROJECTION.format(symbol_id), params={"window": 5, "window_unit": "years", "period": "6M"}
    )

    trend = r.json()["models"][0]["accuracy"]
    assert (trend["status"], trend["samples"], trend["hit_rate"]) == ("not_enough_history", 0, None)
    assert r.json()["target_source"]["accuracy"]["status"] == "not_enough_history"
