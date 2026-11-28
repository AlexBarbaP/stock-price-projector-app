"""Seam 1 of spec 12 ticket 03: the latest `DailyPricesUpdated` fills the projection cache with
every sell-window preset at its suggested period, accuracy included; older entries are pruned;
a settings change reruns labels and the precompute.

A request is "served from the cache" when it runs no model: a counting wrapper over the model
registry sees nothing (`CountingRunners`).
"""

import json
from collections.abc import AsyncIterator
from datetime import date
from typing import Any

import numpy as np
import pytest
import structlog.testing
from httpx import AsyncClient
from sqlalchemy import text

from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application import window_valuations
from app.valuation.application.api import SELL_WINDOW_PRESETS
from app.valuation.domain.horizon import Horizon
from app.valuation.domain.model_result import ModelId, ModelResult
from app.valuation.domain.models import ModelRunner
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.sell_window import SellWindow
from app.valuation.domain.valuation_settings import ValuationSettings
from tests.daily_chain.test_label_change_alert import ChainUnderTest
from tests.support.daily_chain import TUE, WED, DailyChain
from tests.valuation.counting_runners import CountingRunners

PROJECTION = "/api/v1/valuation/symbols/{}/projection"
SETTINGS = "/api/v1/valuation/settings"
UNITS = {"W": "weeks", "M": "months", "Y": "years"}


@pytest.fixture
async def chain(daily_chain: DailyChain) -> AsyncIterator[ChainUnderTest]:
    yield ChainUnderTest(daily_chain)


async def project(client: AsyncClient, symbol_id: SymbolId, window: SellWindow) -> dict[str, Any]:
    response = await client.get(
        PROJECTION.format(symbol_id.value),
        params={"window": window.amount, "window_unit": UNITS[window.unit.value]},
    )
    assert response.status_code == 200, response.text
    return response.json()


async def cached_dates(chain: ChainUnderTest) -> dict[Any, set[date]]:
    async with chain.chain.engine.connect() as conn:
        rows = await conn.execute(
            text("SELECT symbol_id, last_price_date FROM valuation.projection_cache")
        )
        out: dict[Any, set[date]] = {}
        for symbol_id, day in rows:
            out.setdefault(symbol_id, set()).add(day)
        return out


async def settings_document(client: AsyncClient) -> dict[str, Any]:
    doc = (await client.get(SETTINGS)).json()
    del doc["settings_version"]
    return doc


async def test_after_the_latest_day_every_preset_is_served_from_the_cache_with_accuracy(
    chain: ChainUnderTest, logged_in_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = await chain.symbols(2)
    await chain.wednesday()
    await chain.publish(chain.event(WED, ids))

    counting = CountingRunners(monkeypatch)
    for symbol_id in ids:
        for window in SELL_WINDOW_PRESETS:
            body = await project(logged_in_client, symbol_id, window)
            assert body["last_price_date"] == WED.isoformat()
            assert all(m["accuracy"] is not None for m in body["models"])
    assert counting.ran == []


async def test_a_catch_up_day_that_is_not_the_latest_writes_no_cache_entries(
    chain: ChainUnderTest,
) -> None:
    ids = await chain.symbols(2)
    await chain.wednesday()  # both Symbols are priced after Tuesday: it is nobody's last date

    await chain.publish(chain.event(TUE, ids, is_latest=False))

    assert await cached_dates(chain) == {}


async def test_a_symbol_priced_on_a_catch_up_day_but_not_the_latest_is_precomputed_at_its_last_date(
    chain: ChainUnderTest,
) -> None:
    first, second = await chain.symbols(2)
    await chain.wednesday()
    async with chain.chain.engine.begin() as conn:  # the second Symbol has no Wednesday close
        await conn.execute(
            text("DELETE FROM marketdata.price_daily WHERE symbol_id = :id AND day = :day"),
            {"id": second.value, "day": WED},
        )

    await chain.publish(
        chain.event(TUE, [first, second], is_latest=False), chain.event(WED, [first])
    )

    dates = await cached_dates(chain)
    assert dates[first.value] == {WED}
    assert dates[second.value] == {TUE}


async def test_a_straggler_is_precomputed_when_the_days_arrive_in_separate_passes(
    chain: ChainUnderTest,
) -> None:
    first, second = await chain.symbols(2)
    await chain.wednesday()
    async with chain.chain.engine.begin() as conn:  # the second Symbol has no Wednesday close
        await conn.execute(
            text("DELETE FROM marketdata.price_daily WHERE symbol_id = :id AND day = :day"),
            {"id": second.value, "day": WED},
        )

    await chain.publish(chain.event(TUE, [first, second], is_latest=False))
    await chain.publish(chain.event(WED, [first]))

    dates = await cached_dates(chain)
    assert dates[first.value] == {WED}
    assert dates[second.value] == {TUE}


async def test_a_repeated_day_reports_no_cache_entries_written(
    chain: ChainUnderTest, capsys: pytest.CaptureFixture[str]
) -> None:
    ids = await chain.symbols(1)
    await chain.publish(chain.event(TUE, ids))

    capsys.readouterr()
    await chain.publish(chain.event(TUE, ids))  # another event, the entries already cached

    lines = [json.loads(x) for x in capsys.readouterr().out.splitlines() if x.startswith("{")]
    [step] = [x for x in lines if x.get("step") == "valuation"]
    assert step["cache_entries_written"] == 0


async def test_the_next_days_run_prunes_older_entries_of_its_symbols_only(
    chain: ChainUnderTest,
) -> None:
    ids = await chain.symbols(2)
    first, second = ids
    await chain.publish(chain.event(TUE, ids))
    assert set(map(frozenset, (await cached_dates(chain)).values())) == {frozenset({TUE})}
    await chain.wednesday()

    await chain.publish(chain.event(WED, [first]))

    dates = await cached_dates(chain)
    assert dates[first.value] == {WED}
    assert dates[second.value] == {TUE}


async def test_a_settings_change_misses_old_entries_and_its_rerun_fills_new_ones(
    chain: ChainUnderTest, logged_in_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = await chain.symbols(1)
    await chain.announced_tuesday(ids)
    doc = await settings_document(logged_in_client)
    doc["parameters"]["trend_channel_k"] = 2.0
    assert (await logged_in_client.put(SETTINGS, json=doc)).status_code == 200

    counting = CountingRunners(monkeypatch)
    await project(logged_in_client, ids[0], SELL_WINDOW_PRESETS[0])
    assert counting.ran  # before the rerun: the old entries miss under the new parameters
    counting.ran.clear()
    await chain.chain.drain()
    assert counting.ran  # the rerun computed entries for the new parameters
    counting.ran.clear()
    for window in SELL_WINDOW_PRESETS:
        await project(logged_in_client, ids[0], window)
    assert counting.ran == []


async def test_several_settings_saves_in_one_pass_cost_one_rerun(
    chain: ChainUnderTest, logged_in_client: AsyncClient
) -> None:
    ids = await chain.symbols(2)
    await chain.announced_tuesday(ids)
    doc = await settings_document(logged_in_client)
    for k in (2.0, 2.5, 3.0):
        doc["parameters"]["trend_channel_k"] = k
        assert (await logged_in_client.put(SETTINGS, json=doc)).status_code == 200
    log = chain.chain.statements()

    await chain.chain.drain()

    assert log.count("from marketdata.price_daily") == 1


async def test_a_batched_settings_rerun_precomputes_for_the_last_save(
    chain: ChainUnderTest, logged_in_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = await chain.symbols(1)
    await chain.announced_tuesday(ids)
    doc = await settings_document(logged_in_client)
    for k in (2.0, 2.5, 3.0):
        doc["parameters"]["trend_channel_k"] = k
        assert (await logged_in_client.put(SETTINGS, json=doc)).status_code == 200

    await chain.chain.drain()

    counting = CountingRunners(monkeypatch)
    for window in SELL_WINDOW_PRESETS:
        await project(logged_in_client, ids[0], window)
    assert counting.ran == []  # the cache holds entries for the last saved parameters


async def test_a_settings_rerun_logs_a_valuation_step_and_a_notification_step_without_a_run(
    chain: ChainUnderTest, logged_in_client: AsyncClient
) -> None:
    ids = await chain.symbols(1)
    await chain.announced_tuesday(ids)
    doc = await settings_document(logged_in_client)
    doc["thresholds"] = {"lower": -1, "upper": 1}
    assert (await logged_in_client.put(SETTINGS, json=doc)).status_code == 200

    with structlog.testing.capture_logs() as logs:
        await chain.chain.drain()

    steps = [x for x in logs if x["event"] == "chain_step"]
    [valuation] = [x for x in steps if x["step"] == "valuation"]
    assert valuation["correlation_id"] is None
    assert valuation["source"] == "settings"
    assert valuation["labels_announced"] == 1
    assert "is_latest" not in valuation  # no daily run: the claim would be false
    assert "withdrawal" not in {x["step"] for x in steps}  # it ignores a settings rerun
    [notification] = [x for x in steps if x["step"] == "notifications"]
    assert notification["is_latest"] is None  # no daily run: the claim would be false
    assert notification["trading_day"] == TUE.isoformat()


async def test_a_settings_change_that_flips_a_label_raises_one_notification(
    chain: ChainUnderTest, logged_in_client: AsyncClient
) -> None:
    ids = await chain.symbols(1)
    await chain.announced_tuesday(ids)
    doc = await settings_document(logged_in_client)
    doc["thresholds"] = {"lower": -1, "upper": 1}
    assert (await logged_in_client.put(SETTINGS, json=doc)).status_code == 200

    await chain.chain.drain()

    [(_, message, *_rest)] = await chain.notifications()
    assert " → " in message
    await chain.chain.drain()
    assert len(await chain.notifications()) == 1


async def test_every_label_change_on_one_price_date_raises_a_notification(
    chain: ChainUnderTest, logged_in_client: AsyncClient
) -> None:
    ids = await chain.symbols(1)
    await chain.announced_tuesday(ids)
    doc = await settings_document(logged_in_client)
    default = doc["thresholds"]
    for thresholds in ({"lower": -1, "upper": 1}, default, {"lower": -1, "upper": 1}):
        doc["thresholds"] = thresholds
        assert (await logged_in_client.put(SETTINGS, json=doc)).status_code == 200
        await chain.chain.drain()  # A -> B, B -> A, then A -> B again, one price date

    assert len(await chain.notifications()) == 3


async def test_a_failure_on_a_settings_rerun_has_no_job_run_reference(
    chain: ChainUnderTest,
    logged_in_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ids = await chain.symbols(1)
    await chain.announced_tuesday(ids)
    reports: list[tuple[str, str]] = []

    class Recording:
        async def report(self, exc: BaseException, source: str, reference_id: str) -> None:
            reports.append((source, reference_id))

    def broken(settings: ValuationSettings) -> dict[ModelId, ModelRunner]:
        def runner(
            series: PriceSeries, horizon: Horizon, min_points: int, rng: np.random.Generator
        ) -> ModelResult:
            raise RuntimeError("model blew up")

        return {model: runner for model in real(settings)}

    real = window_valuations.model_runners
    monkeypatch.setattr(window_valuations, "model_runners", broken)
    monkeypatch.setattr(chain.chain.app.state, "error_reporter", Recording())
    doc = await settings_document(logged_in_client)
    doc["parameters"]["trend_channel_k"] = 2.0
    assert (await logged_in_client.put(SETTINGS, json=doc)).status_code == 200

    await chain.chain.drain()

    assert reports
    assert all(reference != "None" for _source, reference in reports)


async def test_the_precompute_reads_the_series_once_for_all_symbols_and_presets(
    chain: ChainUnderTest,
) -> None:
    ids = await chain.symbols(4)
    await chain.wednesday()
    log = chain.chain.statements()

    await chain.publish(chain.event(WED, ids))

    assert log.count("from marketdata.price_daily") == 1
