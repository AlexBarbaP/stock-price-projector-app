"""Box 3 rates on real Postgres: repository (seam d) and HTTP API (seam e)."""

from collections.abc import AsyncIterator, Mapping
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from app.platform.clock import FixedClock
from app.shared_kernel import Money
from app.taxation.adapters.outbound.box3_rates import SqlBox3RatesReader, SqlBox3RatesRepository
from app.taxation.domain.box3_rates import EUR, Box3Rates

NOW = datetime(2026, 11, 25, 9, 0, tzinfo=UTC)
BODY = {
    "deemed_return": "0.0604",
    "allowance_per_person": "59357.00",
    "rate": "0.36",
    "fiscal_partner": False,
}


@pytest.fixture
async def engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(text("TRUNCATE taxation.box3_rates"))
    yield eng
    await eng.dispose()


@pytest.fixture
async def client(
    engine: AsyncEngine, logged_in_client: AsyncClient, migrated_app: FastAPI
) -> AsyncClient:
    migrated_app.state.clock = FixedClock(NOW)
    return logged_in_client


async def test_repository_saves_replaces_and_lists_by_year(engine: AsyncEngine) -> None:
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    def rates(year: int, rate: str) -> Box3Rates:
        return Box3Rates.define(
            year=year,
            deemed_return=Decimal("0.06"),
            allowance_per_person=Money(Decimal("57684"), EUR),
            rate=Decimal(rate),
            fiscal_partner=True,
            owners_allocation=None,
            latest_year=2027,
        )

    async with sessions.begin() as session:
        repo = SqlBox3RatesRepository(session)
        await repo.save(rates(2025, "0.36"))
        await repo.save(rates(2024, "0.36"))
        await repo.save(rates(2025, "0.37"))
    async with sessions() as session:
        reader = SqlBox3RatesReader(session)
        assert [r.year for r in await reader.list_all()] == [2024, 2025]
        got = await reader.get(2025)
        assert got is not None
        assert got == rates(2025, "0.37")
        assert got.owners_allocation == Decimal("0.5")
        assert await reader.get(2023) is None


async def test_list_is_empty_when_nothing_entered(client: AsyncClient) -> None:
    response = await client.get("/api/v1/box3/rates")
    assert response.status_code == 200
    assert response.json() == {"items": []}


async def test_create_replace_and_list_ordered_by_year(client: AsyncClient) -> None:
    created = await client.put("/api/v1/box3/rates/2026", json=BODY)
    assert created.status_code == 200
    assert created.json() == {
        "year": 2026,
        "deemed_return": "0.060400",
        "allowance_per_person": "59357.00",
        "rate": "0.360000",
        "fiscal_partner": False,
        "owners_allocation": "1.000000",
    }
    assert (await client.get("/api/v1/box3/rates")).json() == {"items": [created.json()]}
    assert (await client.put("/api/v1/box3/rates/2025", json=BODY)).status_code == 200
    replaced = await client.put(
        "/api/v1/box3/rates/2026", json={**BODY, "rate": "0.30", "fiscal_partner": True}
    )
    assert replaced.json()["owners_allocation"] == "0.500000"
    items = (await client.get("/api/v1/box3/rates")).json()["items"]
    assert [i["year"] for i in items] == [2025, 2026]
    assert Decimal(items[1]["rate"]) == Decimal("0.30")
    assert items[1]["fiscal_partner"] is True


async def test_a_whole_number_allowance_is_shown_with_two_decimals(client: AsyncClient) -> None:
    response = await client.put(
        "/api/v1/box3/rates/2026", json={**BODY, "allowance_per_person": "59357"}
    )
    assert response.json()["allowance_per_person"] == "59357.00"
    listed = (await client.get("/api/v1/box3/rates")).json()["items"][0]
    assert listed["allowance_per_person"] == "59357.00"


async def _refused(client: AsyncClient, year: int, body: Mapping[str, object], field: str) -> None:
    response = await client.put(f"/api/v1/box3/rates/{year}", json=body)
    assert response.status_code == 422, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    assert field in [e["loc"][-1] for e in response.json()["errors"]]
    assert (await client.get("/api/v1/box3/rates")).json() == {"items": []}


@pytest.mark.parametrize("field", ["deemed_return", "rate"])
@pytest.mark.parametrize("value", ["-0.1", "1.1"])
async def test_fraction_out_of_range_is_refused(
    client: AsyncClient, field: str, value: str
) -> None:
    await _refused(client, 2026, {**BODY, field: value}, field)


async def test_negative_allowance_is_refused(client: AsyncClient) -> None:
    await _refused(client, 2026, {**BODY, "allowance_per_person": "-1"}, "allowance_per_person")


async def test_allocation_without_partner_is_refused(client: AsyncClient) -> None:
    await _refused(client, 2026, {**BODY, "owners_allocation": "0.5"}, "owners_allocation")


async def test_allocation_out_of_range_with_partner_is_refused(client: AsyncClient) -> None:
    body = {**BODY, "fiscal_partner": True, "owners_allocation": "1.5"}
    await _refused(client, 2026, body, "owners_allocation")


@pytest.mark.parametrize("year", [1999, 2028])
async def test_year_out_of_range_is_refused(client: AsyncClient, year: int) -> None:
    await _refused(client, year, BODY, "year")


async def test_next_year_is_accepted(client: AsyncClient) -> None:
    assert (await client.put("/api/v1/box3/rates/2027", json=BODY)).status_code == 200


async def test_missing_field_is_refused(client: AsyncClient) -> None:
    await _refused(client, 2026, {k: v for k, v in BODY.items() if k != "rate"}, "rate")


async def test_endpoints_need_a_session(migrated_app: FastAPI) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=migrated_app), base_url="https://test"
    ) as anonymous:
        assert (await anonymous.get("/api/v1/box3/rates")).status_code == 401
        assert (await anonymous.put("/api/v1/box3/rates/2026", json=BODY)).status_code == 401
