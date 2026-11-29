"""The valuation settings endpoints and their persistence on real Postgres (HTTP seam)."""

import copy
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from tests.marketdata.fakes import FAKE_ISIN
from tests.support.events import clear_event_tables

URL = "/api/v1/valuation/settings"
PROJECTION = "/api/v1/valuation/symbols/{}/projection"
PROBLEM = "application/problem+json"
DERIVED = (
    "weight_shares",
    "weight_share_total",
    "weight_total",
    "period_rule_labels",
    "model_names",
)


@pytest.fixture
async def engine(migrated_url: str, logged_in_client: AsyncClient):
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE valuation.valuation_settings, valuation.outbox, valuation.outbox_delivery"
            )
        )
    yield eng
    async with eng.begin() as conn:  # the defaults again: no settings test leaks to another file
        await conn.execute(text("TRUNCATE valuation.valuation_settings"))
    await clear_event_tables(eng)
    await eng.dispose()


async def _document(client: AsyncClient) -> dict[str, Any]:
    body = (await client.get(URL)).json()
    del body["settings_version"]
    for derived in DERIVED:
        del body[derived]
    return body


async def _outbox(engine: AsyncEngine) -> list[Any]:
    async with engine.connect() as conn:
        return list(
            (
                await conn.execute(
                    text("SELECT event_type, payload FROM valuation.outbox ORDER BY occurred_at")
                )
            ).all()
        )


async def test_the_first_read_returns_the_defaults(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    r = await logged_in_client.get(URL)

    assert r.status_code == 200
    body = r.json()
    assert body["settings_version"] == 0
    assert body["default_model"] is None
    assert body["thresholds"] == {"lower": -33, "upper": 33}
    assert body["parameters"]["trend_channel_k"] == 1.0
    assert body["parameters"]["monte_carlo_paths"] == 10_000
    assert body["weights"] == {
        "trend_channel": "25.00",
        "monte_carlo": "25.00",
        "record_high": "25.00",
        "technical": "25.00",
    }
    assert body["weight_total"] == "100.00"
    assert body["min_points"] == {
        "trend_channel": 250,
        "monte_carlo": 60,
        "record_high": 250,
        "technical": 200,
    }
    assert body["period_rule"]["longer"] == "MAX"
    assert [s["period"] for s in body["period_rule"]["steps"]] == ["1Y", "3Y", "5Y"]


async def test_an_update_then_a_read_round_trips_and_writes_one_outbox_row(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    doc = await _document(logged_in_client)
    doc["default_model"] = "technical"
    doc["thresholds"] = {"lower": -10, "upper": 5}
    doc["parameters"]["trend_channel_k"] = 2.0
    doc["weights"] = {
        "trend_channel": "25.00",
        "monte_carlo": "25.00",
        "record_high": "24.50",
        "technical": "25.50",
    }

    put = await logged_in_client.put(URL, json=doc)

    assert put.status_code == 200
    assert put.json()["settings_version"] == 1
    got = (await logged_in_client.get(URL)).json()
    assert {k: v for k, v in got.items() if k not in DERIVED} == {**doc, "settings_version": 1}
    [row] = await _outbox(engine)
    assert row.event_type == "valuation.ValuationSettingsChanged"
    assert row.payload["settings_version"] == 1
    assert row.payload["changed"] == ["target_source", "weights", "thresholds", "parameters"]


async def test_putting_the_same_document_again_changes_nothing(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    doc = await _document(logged_in_client)
    doc["thresholds"] = {"lower": -10, "upper": 5}
    await logged_in_client.put(URL, json=doc)

    again = await logged_in_client.put(URL, json=doc)

    assert again.json()["settings_version"] == 1
    assert len(await _outbox(engine)) == 1


async def test_a_rejected_update_leaves_no_row_and_no_event(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    doc = await _document(logged_in_client)
    doc["thresholds"] = {"lower": 5, "upper": -10}

    r = await logged_in_client.put(URL, json=doc)

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    assert (await logged_in_client.get(URL)).json()["settings_version"] == 0
    assert await _outbox(engine) == []


@pytest.mark.parametrize(
    ("path", "value", "loc"),
    [
        (
            ("weights",),
            {"trend_channel": 0, "monte_carlo": 100, "record_high": 0, "technical": 0},
            ["body", "weights"],
        ),
        (("min_points", "technical"), 100, ["body", "min_points", "technical"]),
        (("thresholds",), {"lower": 5, "upper": -10}, ["body", "thresholds"]),
        (
            ("period_rule",),
            {
                "steps": [{"max_days": 90, "period": "1Y"}, {"max_days": 30, "period": "3Y"}],
                "longer": "MAX",
            },
            ["body", "period_rule"],
        ),
    ],
)
async def test_a_whole_document_rule_points_at_the_field_it_breaks(
    logged_in_client: AsyncClient,
    engine: AsyncEngine,
    path: tuple[str, ...],
    value: object,
    loc: list[str],
):
    doc = copy.deepcopy(await _document(logged_in_client))
    target = doc
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value

    r = await logged_in_client.put(URL, json=doc)

    assert r.status_code == 422
    assert r.json()["errors"][0]["loc"] == loc


async def test_a_stale_settings_version_is_a_409_and_changes_nothing(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    doc = await _document(logged_in_client)
    doc["thresholds"] = {"lower": -10, "upper": 5}
    assert (await logged_in_client.put(URL, json={**doc, "settings_version": 0})).status_code == 200
    doc["thresholds"] = {"lower": -20, "upper": 5}

    stale = await logged_in_client.put(URL, json={**doc, "settings_version": 0})

    assert stale.status_code == 409
    assert stale.headers["content-type"].startswith(PROBLEM)
    got = (await logged_in_client.get(URL)).json()
    assert got["thresholds"] == {"lower": -10, "upper": 5}
    assert len(await _outbox(engine)) == 1
    current = await logged_in_client.put(URL, json={**doc, "settings_version": 1})
    assert current.status_code == 200 and current.json()["settings_version"] == 2


async def test_only_monte_carlo_weighted_is_a_422(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    doc = await _document(logged_in_client)
    doc["weights"] = {"trend_channel": 0, "monte_carlo": 100, "record_high": 0, "technical": 0}

    r = await logged_in_client.put(URL, json=doc)

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("weights", "technical"), 101),
        (("weights", "technical"), -1),
        (("parameters", "trend_channel_k"), 0),
        (("parameters", "monte_carlo_paths"), 999),
        (("parameters", "monte_carlo_paths"), 50_001),
        (("parameters", "technical", "rsi_length"), 1),
        (("min_points", "record_high"), 1),
        (("min_points", "technical"), 100),
        (("thresholds", "lower"), 0),
        (
            ("period_rule", "steps"),
            [{"max_days": 90, "period": "1Y"}, {"max_days": 30, "period": "3Y"}],
        ),
    ],
)
async def test_invalid_values_are_a_422_problem(
    logged_in_client: AsyncClient, engine: AsyncEngine, path: tuple[str, ...], value: object
):
    doc = copy.deepcopy(await _document(logged_in_client))
    target = doc
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value

    r = await logged_in_client.put(URL, json=doc)

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)


async def test_stored_settings_drive_the_projection(
    symbols_client: AsyncClient, marketdata_engine: AsyncEngine, engine: AsyncEngine
):
    logged_in_client = symbols_client
    symbol = (
        await logged_in_client.post(
            "/api/v1/symbols", json={"isin": FAKE_ISIN, "exchange": "XETR", "ticker": "FAKE.DE"}
        )
    ).json()["id"]
    async with marketdata_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO marketdata.price_daily (symbol_id, day, adjusted_close)"
                " SELECT :id, d::date,"
                " round((100 + 0.1 * (d::date - date '2024-01-01')"
                "        + 3 * sin((d::date - date '2024-01-01') / 7.0))::numeric, 4)"
                " FROM generate_series(date '2024-01-01', date '2025-12-31', interval '1 day') d"
            ),
            {"id": symbol},
        )
    before = (await logged_in_client.get(PROJECTION.format(symbol))).json()
    doc = await _document(logged_in_client)
    doc["parameters"]["trend_channel_k"] = 2.0
    await logged_in_client.put(URL, json=doc)

    after = (await logged_in_client.get(PROJECTION.format(symbol))).json()

    def width(body: dict[str, Any]) -> float:
        t = body["models"][0]["targets"]
        return float(t["high"]) - float(t["low"])

    assert width(after) > width(before)


async def test_the_monte_carlo_weight_is_stored_as_sent(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    """Spec 14 ticket 05: the backend keeps a non-zero Monte Carlo weight (the form that sent 0
    was frontend-only, ticket 09)."""
    doc = await _document(logged_in_client)
    doc["weights"] = {"trend_channel": 25, "monte_carlo": 50, "record_high": 15, "technical": 10}

    put = await logged_in_client.put(URL, json=doc)

    assert put.json()["weights"]["monte_carlo"] == "50.00"
    assert (await logged_in_client.get(URL)).json()["weights"]["monte_carlo"] == "50.00"


async def test_the_settings_carry_each_models_share_of_targets_and_score(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    doc = await _document(logged_in_client)
    doc["weights"] = {
        "trend_channel": 25,
        "monte_carlo": 50,
        "record_high": 12.5,
        "technical": 12.5,
    }

    await logged_in_client.put(URL, json=doc)
    shares = (await logged_in_client.get(URL)).json()["weight_shares"]

    assert shares == {
        "trend_channel": {"targets": "0.2500", "score": "0.5000"},
        "monte_carlo": {"targets": "0.5000", "score": "0.0000"},
        "record_high": {"targets": "0.1250", "score": "0.2500"},
        "technical": {"targets": "0.1250", "score": "0.2500"},
    }


async def test_the_shares_are_rounded_to_four_places(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    doc = await _document(logged_in_client)
    doc["weights"] = {
        "trend_channel": 33.34,
        "monte_carlo": 0,
        "record_high": 33.33,
        "technical": 33.33,
    }

    await logged_in_client.put(URL, json=doc)
    shares = (await logged_in_client.get(URL)).json()["weight_shares"]

    assert shares["trend_channel"] == {"targets": "0.3334", "score": "0.3334"}
    assert shares["monte_carlo"] == {"targets": "0.0000", "score": "0.0000"}


async def test_the_share_totals_are_summed_before_rounding(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    doc = await _document(logged_in_client)
    doc["weights"] = {
        "trend_channel": 33.34,
        "monte_carlo": 0,
        "record_high": 33.33,
        "technical": 33.33,
    }

    await logged_in_client.put(URL, json=doc)
    body = (await logged_in_client.get(URL)).json()

    assert body["weight_share_total"] == {"targets": "1.0000", "score": "1.0000"}


async def test_every_model_is_named_as_the_projection_names_it(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    body = (await logged_in_client.get(URL)).json()

    assert body["model_names"] == {
        "trend_channel": "Log-linear trend channel",
        "monte_carlo": "Monte Carlo (GBM)",
        "record_high": "Record high / drawdown",
        "technical": "Technical indicators",
    }


async def test_the_period_rule_steps_are_named_by_their_sell_window(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    defaults = (await logged_in_client.get(URL)).json()["period_rule_labels"]
    doc = await _document(logged_in_client)
    doc["period_rule"]["steps"] = [
        {"max_days": 45, "period": "1Y"},
        {"max_days": 91.3125, "period": "3Y"},
        {"max_days": 365.25, "period": "3Y"},
    ]

    await logged_in_client.put(URL, json=doc)
    custom = (await logged_in_client.get(URL)).json()["period_rule_labels"]

    assert defaults == {
        "steps": ["Up to 1 month", "Up to 6 months", "Up to 2 years"],
        "longer": "Longer than 2 years",
    }
    assert custom == {
        "steps": ["Up to 45 days", "Up to 3 months", "Up to 1 year"],
        "longer": "Longer than 1 year",
    }


async def test_the_defaults_endpoint_returns_the_defaults_whatever_is_stored(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    doc = await _document(logged_in_client)
    doc["thresholds"] = {"lower": -10, "upper": 5}
    await logged_in_client.put(URL, json=doc)

    r = await logged_in_client.get(f"{URL}/defaults")

    assert r.status_code == 200
    body = r.json()
    assert body["settings_version"] == 0
    assert body["thresholds"] == {"lower": -33, "upper": 33}
    assert body["weights"] == {
        "trend_channel": "25.00",
        "monte_carlo": "25.00",
        "record_high": "25.00",
        "technical": "25.00",
    }
    assert body["weight_shares"]["monte_carlo"] == {"targets": "0.2500", "score": "0.0000"}


async def test_reset_restores_the_defaults_and_bumps_the_version(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    doc = await _document(logged_in_client)
    doc["default_model"] = "technical"
    doc["thresholds"] = {"lower": -10, "upper": 5}
    doc["weights"] = {"trend_channel": 20, "monte_carlo": 30, "record_high": 10, "technical": 40}
    doc["parameters"]["trend_channel_k"] = 3
    doc["parameters"]["monte_carlo_paths"] = 2000
    doc["parameters"]["technical"]["rsi_length"] = 21
    doc["period_rule"]["longer"] = "1Y"
    doc["min_points"] = {
        "trend_channel": 299,
        "monte_carlo": 298,
        "record_high": 297,
        "technical": 296,
    }
    put = await logged_in_client.put(URL, json=doc)
    assert put.status_code == 200, put.text

    r = await logged_in_client.post(f"{URL}/reset")
    defaults = (await logged_in_client.get(f"{URL}/defaults")).json()

    assert r.status_code == 200
    body = r.json()
    assert body["settings_version"] == 2
    assert {k: v for k, v in body.items() if k != "settings_version"} == {
        k: v for k, v in defaults.items() if k != "settings_version"
    }
    assert (await logged_in_client.get(URL)).json() == body
    assert len(await _outbox(engine)) == 2


async def test_reset_of_untouched_settings_changes_nothing(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    r = await logged_in_client.post(f"{URL}/reset")

    assert r.json()["settings_version"] == 0
    assert await _outbox(engine) == []


async def test_no_session_is_a_401(migrated_app: FastAPI):
    async with AsyncClient(
        transport=ASGITransport(app=migrated_app, raise_app_exceptions=False),
        base_url="https://test",
    ) as anonymous:
        assert (await anonymous.get(URL)).status_code == 401
        assert (await anonymous.put(URL, json={})).status_code == 401
        assert (await anonymous.get(f"{URL}/defaults")).status_code == 401
        assert (await anonymous.post(f"{URL}/reset")).status_code == 401


async def test_the_settings_and_the_outbox_row_roll_back_together(engine: AsyncEngine):
    from datetime import UTC, datetime
    from uuid import uuid4

    from sqlalchemy.ext.asyncio import AsyncSession

    from app.platform.clock import FixedClock
    from app.platform.events.outbox import OutboxEventPublisher
    from app.valuation.adapters.outbound.settings_store import SqlValuationSettingsRepository
    from app.valuation.application.update_valuation_settings import UpdateValuationSettings
    from app.valuation.domain.valuation import LabelThresholds

    class Ids:
        def new_id(self):
            return uuid4()

    async with AsyncSession(engine) as session:
        command = UpdateValuationSettings(
            SqlValuationSettingsRepository(session),
            OutboxEventPublisher(session, "valuation"),
            FixedClock(datetime(2026, 1, 8, tzinfo=UTC)),
            Ids(),
        )
        await command(thresholds=LabelThresholds(-10, 5))
        await session.rollback()

    assert await _outbox(engine) == []
    async with AsyncSession(engine) as session:
        assert (await SqlValuationSettingsRepository(session).get()).settings_version == 0


async def test_the_store_refuses_a_save_that_does_not_follow_the_stored_version(
    engine: AsyncEngine,
):
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.valuation.adapters.outbound.settings_store import SqlValuationSettingsRepository
    from app.valuation.application.errors import StaleSettingsError
    from app.valuation.domain.valuation_settings import ValuationSettings

    async with AsyncSession(engine) as session:
        repo = SqlValuationSettingsRepository(session)
        with pytest.raises(StaleSettingsError):
            await repo.save(ValuationSettings(settings_version=2))  # nothing stored yet
        await repo.save(ValuationSettings(settings_version=1))
        with pytest.raises(StaleSettingsError):
            await repo.save(ValuationSettings(settings_version=1))  # a second writer of version 1
        await repo.save(ValuationSettings(settings_version=2))
        await session.rollback()


def _with_weights(doc: dict[str, Any], **weights: Any) -> dict[str, Any]:
    return {**doc, "weights": weights}


async def test_a_save_totalling_100_is_stored_as_sent(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    doc = await _document(logged_in_client)
    sent = {
        "trend_channel": "33.34",
        "monte_carlo": "0",
        "record_high": "33.33",
        "technical": "33.33",
    }

    put = await logged_in_client.put(URL, json=_with_weights(doc, **sent))

    assert put.status_code == 200, put.text
    stored = (await logged_in_client.get(URL)).json()
    assert stored["weights"] == {**sent, "monte_carlo": "0.00"}
    assert stored["weight_total"] == "100.00"


@pytest.mark.parametrize("technical", ["24.99", "25.01"])
async def test_a_save_not_totalling_100_is_a_422_naming_the_total(
    logged_in_client: AsyncClient, engine: AsyncEngine, technical: str
):
    doc = await _document(logged_in_client)
    weights = {
        "trend_channel": "25",
        "monte_carlo": "25",
        "record_high": "25",
        "technical": technical,
    }

    r = await logged_in_client.put(URL, json=_with_weights(doc, **weights))

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    [error] = r.json()["errors"]
    assert error["loc"] == ["body", "weights"]
    total = "99.99" if technical == "24.99" else "100.01"
    assert total in error["msg"]
    assert (await logged_in_client.get(URL)).json()["settings_version"] == 0


async def test_a_weight_with_more_than_two_decimals_is_a_422(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    doc = await _document(logged_in_client)
    weights = {
        "trend_channel": "25.005",
        "monte_carlo": "24.995",
        "record_high": "25",
        "technical": "25",
    }

    r = await logged_in_client.put(URL, json=_with_weights(doc, **weights))

    assert r.status_code == 422
