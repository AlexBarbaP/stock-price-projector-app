"""The Postgres projection cache (integration) and the cache behind the projection endpoint."""

from dataclasses import replace
from datetime import date
from typing import Any
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.shared_kernel.symbol_id import SymbolId
from app.valuation.adapters.outbound.projection_cache_store import SqlProjectionCache, from_payload
from app.valuation.domain.accuracy import (
    DEFAULT_MIN_SAMPLES,
    Measured,
    NotApplicable,
    NotEnoughHistory,
)
from app.valuation.domain.model_result import ModelId, ModelResult, ModelWarning
from app.valuation.domain.projection_cache import ModelCacheKey
from app.valuation.domain.valuation import TargetPrices
from tests.valuation.counting_runners import CountingRunners
from tests.valuation.test_valuation_api import PROJECTION, symbol_with_prices

KEY = ModelCacheKey(
    symbol_id=SymbolId(uuid4()),
    model=ModelId.MONTE_CARLO,
    period="1Y",
    window="1 month",
    parameters_hash="a" * 64,
    last_price_date=date(2026, 1, 8),
)
RESULT = ModelResult(
    model=ModelId.MONTE_CARLO,
    targets=TargetPrices(90.5, 100.25, 120.0),
    score=None,
    warnings=(ModelWarning.too_few_data(ModelId.MONTE_CARLO, have=10, need=60),),
    touch_probability=0.25,
)
NO_VALUE = ModelResult.no_value(ModelId.TECHNICAL, "not enough closes", score=12.5)


@pytest.fixture
async def session(marketdata_engine: AsyncEngine):
    async with AsyncSession(marketdata_engine) as s:
        await s.execute(text("TRUNCATE valuation.projection_cache"))
        await s.commit()
        yield s


async def test_put_then_get_round_trips_results(session: AsyncSession) -> None:
    cache = SqlProjectionCache(session)
    tech_key = replace(KEY, model=ModelId.TECHNICAL, parameters_hash="b" * 64)

    await cache.put_many({KEY: RESULT, tech_key: NO_VALUE})
    await session.commit()

    assert await cache.get_many([KEY, tech_key]) == {
        ModelId.MONTE_CARLO: RESULT,
        ModelId.TECHNICAL: NO_VALUE,
    }


async def test_a_result_version_mismatch_misses(session: AsyncSession) -> None:
    cache = SqlProjectionCache(session)
    await cache.put_many({KEY: RESULT})

    assert await cache.get_many([replace(KEY, result_version=KEY.result_version + 1)]) == {}


async def test_each_accuracy_result_round_trips_with_its_model_result(
    session: AsyncSession,
) -> None:
    cache = SqlProjectionCache(session)
    entries = {
        KEY: replace(RESULT, accuracy=Measured(0.625, -0.0312, 0.05, 240, min_samples=12)),
        replace(KEY, model=ModelId.TECHNICAL): replace(
            NO_VALUE, accuracy=NotApplicable("No targets for windows over 3 months")
        ),
        replace(KEY, model=ModelId.RECORD_HIGH): ModelResult(
            ModelId.RECORD_HIGH,
            TargetPrices(1.0, 2.0, 3.0),
            accuracy=NotEnoughHistory(7, min_samples=9),
        ),
    }

    await cache.put_many(entries)

    assert await cache.get_many(list(entries)) == {k.model: r for k, r in entries.items()}


def test_an_old_cached_payload_without_min_samples_reads_the_default() -> None:
    base: dict[str, Any] = {
        "targets": None,
        "score": None,
        "no_value_reason": "n/a",
        "warnings": [],
    }
    measured: dict[str, Any] = {
        "status": "measured",
        "hit_rate": 0.5,
        "median_error": 0.0,
        "median_abs_error": 0.1,
        "samples": 30,
    }
    short: dict[str, Any] = {"status": "not_enough_history", "samples": 3}

    for accuracy, expected in (
        (measured, Measured(0.5, 0.0, 0.1, 30, min_samples=DEFAULT_MIN_SAMPLES)),
        (short, NotEnoughHistory(3, min_samples=DEFAULT_MIN_SAMPLES)),
    ):
        payload: dict[str, Any] = {**base, "touch_probability": None, "accuracy": accuracy}
        assert from_payload(ModelId.MONTE_CARLO, payload).accuracy == expected


async def test_a_different_hash_or_date_misses_and_a_repeat_put_keeps_the_first(
    session: AsyncSession,
) -> None:
    cache = SqlProjectionCache(session)
    await cache.put_many({KEY: RESULT})
    await cache.put_many({KEY: NO_VALUE})

    assert await cache.get_many([replace(KEY, parameters_hash="c" * 64)]) == {}
    assert await cache.get_many([replace(KEY, last_price_date=date(2026, 1, 9))]) == {}
    assert await cache.get_many([KEY]) == {ModelId.MONTE_CARLO: RESULT}


async def test_put_many_returns_the_number_of_rows_inserted(session: AsyncSession) -> None:
    cache = SqlProjectionCache(session)
    tech_key = replace(KEY, model=ModelId.TECHNICAL, parameters_hash="b" * 64)

    assert await cache.put_many({KEY: RESULT}) == 1
    assert await cache.put_many({KEY: NO_VALUE, tech_key: NO_VALUE}) == 1  # KEY is kept
    assert await cache.put_many({}) == 0


async def test_two_identical_projection_requests_read_the_cache_and_run_no_model_second(
    symbols_client: AsyncClient,
    marketdata_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    symbol_id = await symbol_with_prices(symbols_client, marketdata_engine)
    runners = CountingRunners(monkeypatch)
    params = {"window": 1, "window_unit": "months"}

    first = await symbols_client.get(PROJECTION.format(symbol_id), params=params)
    assert len(runners.ran) == 4
    runners.ran.clear()
    second = await symbols_client.get(PROJECTION.format(symbol_id), params=params)

    assert first.status_code == second.status_code == 200
    assert runners.ran == []
    assert second.json()["models"] == first.json()["models"]


async def test_get_many_refuses_keys_of_different_symbols(session: AsyncSession) -> None:
    other = replace(KEY, symbol_id=SymbolId(uuid4()))

    with pytest.raises(ValueError, match="one Symbol"):
        await SqlProjectionCache(session).get_many([KEY, other])
