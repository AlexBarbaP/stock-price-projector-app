"""Guard tests for the N+1 detector (spec 00b, W25) against the container database."""

from collections.abc import AsyncGenerator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.platform.app_factory import create_app
from app.platform.settings import Settings
from tests.support.n_plus_one import (
    REPEAT_THRESHOLD,
    NPlusOneError,
    normalise_sql,
    query_budget,
)

ONE = text("SELECT id FROM generate_series(1, 5) AS id WHERE id = :id")


@pytest.fixture
async def engine(postgres_url: str) -> AsyncGenerator[AsyncEngine]:
    eng = create_async_engine(postgres_url)
    yield eng
    await eng.dispose()


async def _select_n_times(engine: AsyncEngine, n: int) -> None:
    async with engine.connect() as conn:
        for i in range(n):
            await conn.execute(ONE, {"id": i})


def test_shape_ignores_values_params_and_in_list_length():
    a = normalise_sql("SELECT * FROM t WHERE id = $1::INTEGER AND n = 7 AND s = 'x'")
    b = normalise_sql("select *  from t\nwhere id = $9 and n = 42 and s = 'it''s'")
    assert a == b
    assert normalise_sql("SELECT 1 FROM t WHERE id IN ($1, $2, $3)") == normalise_sql(
        "SELECT 1 FROM t WHERE id IN ($1)"
    )


async def test_four_repeats_in_one_scope_fail_and_name_the_shape(engine: AsyncEngine):
    with pytest.raises(NPlusOneError) as exc, query_budget():
        await _select_n_times(engine, REPEAT_THRESHOLD + 1)
    assert "4x (limit 3)" in str(exc.value)
    assert "generate_series" in str(exc.value)


async def test_three_repeats_pass(engine: AsyncEngine):
    with query_budget():
        await _select_n_times(engine, REPEAT_THRESHOLD)


async def test_one_batched_select_passes(engine: AsyncEngine):
    with query_budget() as counts:
        async with engine.connect() as conn:
            rows = await conn.execute(
                text("SELECT id FROM generate_series(1, 5) AS id WHERE id IN (1, 2, 3, 4)")
            )
            assert len(rows.all()) == 4
    assert sum(counts.values()) == 1


async def test_separate_scopes_do_not_accumulate(engine: AsyncEngine):
    for _ in range(3):
        with query_budget():
            await _select_n_times(engine, REPEAT_THRESHOLD)


async def test_request_repeating_a_query_fails_through_the_http_layer(postgres_url: str):
    app: FastAPI = create_app(Settings(db_password="test", database_url=postgres_url))

    @app.get("/_test/n-plus-one")
    async def repeated() -> dict[str, int]:  # pyright: ignore[reportUnusedFunction]
        async with app.state.session_factory() as session:
            for i in range(REPEAT_THRESHOLD + 1):
                await session.execute(ONE, {"id": i})
        return {"ok": 1}

    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test"
    ) as c:
        with pytest.raises(NPlusOneError, match="4x"):
            await c.get("/_test/n-plus-one")


async def test_savepoints_are_not_counted_as_a_repeated_shape(engine: AsyncEngine):
    # Each new transaction restarts SQLAlchemy's savepoint counter, so the same
    # `SAVEPOINT sa_savepoint_1` shape recurs by design (one per handler call, per module).
    with query_budget() as counts:
        for n in range(REPEAT_THRESHOLD + 2):
            async with engine.connect() as conn, conn.begin(), conn.begin_nested():
                await conn.execute(text(f"SELECT 1 AS c{n}"))
    assert not any("savepoint" in shape for shape in counts)
