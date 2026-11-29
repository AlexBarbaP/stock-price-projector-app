"""The Withdrawal year and Withdrawal settings endpoints on real Postgres (HTTP seam)."""

from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.platform.clock import FixedClock
from app.shared_kernel.money import Money
from app.withdrawal.adapters.outbound.stores import (
    SqlWithdrawalSettingsRepository,
    SqlWithdrawalYearRepository,
)
from app.withdrawal.domain.portfolio_label import ValuationScaling
from app.withdrawal.domain.withdrawal_settings import WithdrawalSettings
from app.withdrawal.domain.withdrawal_year import YEAR_CURRENCY, WithdrawalYear

YEAR = "/api/v1/withdrawal/years/{}"
SETTINGS = "/api/v1/withdrawal/settings"
PROBLEM = "application/problem+json"


async def test_an_unset_year_answers_200_with_a_null_target(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    r = await logged_in_client.get(YEAR.format(2026))

    assert r.status_code == 200
    assert r.json() == {
        "year": 2026,
        "target": None,
        "dividends_count": True,
        "previous_target": None,
    }


async def test_a_put_then_a_get_round_trips(logged_in_client: AsyncClient, engine: AsyncEngine):
    put = await logged_in_client.put(
        YEAR.format(2026), json={"target": "12000.00", "dividends_count": False}
    )

    assert put.status_code == 200
    got = (await logged_in_client.get(YEAR.format(2026))).json()
    assert got == {
        "year": 2026,
        "target": "12000.00",
        "dividends_count": False,
        "previous_target": None,
    }
    assert put.json() == got


async def test_dividends_default_to_yes_and_a_second_put_replaces(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    await logged_in_client.put(YEAR.format(2026), json={"target": "100"})
    first = (await logged_in_client.get(YEAR.format(2026))).json()
    await logged_in_client.put(
        YEAR.format(2026), json={"target": "250.5", "dividends_count": False}
    )
    second = (await logged_in_client.get(YEAR.format(2026))).json()

    assert first["dividends_count"] is True
    assert Decimal(second["target"]) == Decimal("250.50")
    assert second["dividends_count"] is False


async def test_the_previous_years_target_is_served_but_not_copied(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    await logged_in_client.put(YEAR.format(2025), json={"target": "9000"})

    r = await logged_in_client.get(YEAR.format(2026))

    body = r.json()
    assert body["target"] is None
    assert Decimal(body["previous_target"]) == Decimal(9000)


async def test_a_zero_target_is_allowed(logged_in_client: AsyncClient, engine: AsyncEngine):
    r = await logged_in_client.put(YEAR.format(2026), json={"target": "0"})

    assert r.status_code == 200
    assert Decimal(r.json()["target"]) == 0


@pytest.mark.parametrize(
    "body",
    [
        {"target": "-1"},
        {"target": "abc"},
        {"target": None},
        {},
        {"target": "10.123"},
        {"target": "10", "dividends_count": "maybe"},
    ],
)
async def test_an_invalid_target_is_a_422_problem(
    logged_in_client: AsyncClient, engine: AsyncEngine, body: dict[str, object]
):
    r = await logged_in_client.put(YEAR.format(2026), json=body)

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    assert (await logged_in_client.get(YEAR.format(2026))).json()["target"] is None


async def test_a_year_out_of_range_is_a_422_problem(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    r = await logged_in_client.get(YEAR.format(1500))

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)


async def test_the_year_endpoints_need_a_session(client: AsyncClient):
    assert (await client.get(YEAR.format(2026))).status_code == 401
    assert (await client.put(YEAR.format(2026), json={"target": "1"})).status_code == 401
    assert (await client.get(SETTINGS)).status_code == 401
    assert (await client.get("/api/v1/withdrawal/plan")).status_code == 401
    assert (await client.get("/api/v1/withdrawal/plan/history")).status_code == 401


async def test_the_settings_start_at_the_seeded_defaults(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    r = await logged_in_client.get(SETTINGS)

    assert r.status_code == 200
    scaling = r.json()["scaling"]
    assert {k: Decimal(v) for k, v in scaling.items()} == {
        "overpriced": Decimal("1.5"),
        "on_price": Decimal("0.75"),
        "underpriced": Decimal(0),
    }


async def test_a_settings_put_then_a_get_round_trips(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    scaling = {"overpriced": "2.25", "on_price": "1", "underpriced": "0.1"}

    put = await logged_in_client.put(SETTINGS, json={"scaling": scaling})

    assert put.status_code == 200
    got = (await logged_in_client.get(SETTINGS)).json()["scaling"]
    assert {k: Decimal(v) for k, v in got.items()} == {k: Decimal(v) for k, v in scaling.items()}
    assert put.json()["scaling"] == got


@pytest.mark.parametrize(
    "scaling",
    [
        {"overpriced": "3.01", "on_price": "1", "underpriced": "0"},
        {"overpriced": "1", "on_price": "-0.1", "underpriced": "0"},
        {"overpriced": "1", "on_price": "1", "underpriced": "0.123"},
        {"overpriced": "1", "on_price": "1"},
    ],
)
async def test_an_out_of_range_multiplier_is_a_422_problem_and_changes_nothing(
    logged_in_client: AsyncClient, engine: AsyncEngine, scaling: dict[str, str]
):
    r = await logged_in_client.put(SETTINGS, json={"scaling": scaling})

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    assert Decimal(
        (await logged_in_client.get(SETTINGS)).json()["scaling"]["overpriced"]
    ) == Decimal("1.5")


async def test_the_boundaries_zero_and_three_are_accepted(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    r = await logged_in_client.put(
        SETTINGS, json={"scaling": {"overpriced": "3", "on_price": "0", "underpriced": "3.00"}}
    )

    assert r.status_code == 200


async def test_repositories_round_trip_the_aggregates(engine: AsyncEngine):
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    year = WithdrawalYear(2027, Money(Decimal("1234.50"), YEAR_CURRENCY), dividends_count=False)
    settings = WithdrawalSettings(ValuationScaling(Decimal("2"), Decimal("1.25"), Decimal("0.5")))
    async with sessions.begin() as session:
        await SqlWithdrawalYearRepository(session).save(year)
        await SqlWithdrawalSettingsRepository(session).save(settings)

    async with sessions() as session:
        assert await SqlWithdrawalYearRepository(session).get(2027) == year
        assert await SqlWithdrawalYearRepository(session).get(2028) is None
        assert await SqlWithdrawalSettingsRepository(session).get() == settings


async def test_the_selectable_years_are_this_year_and_next_year(
    logged_in_client: AsyncClient, clock: FixedClock
):
    r = await logged_in_client.get("/api/v1/withdrawal/years")

    assert r.status_code == 200
    assert r.json() == {"current": 2026, "years": [2026, 2027]}


async def test_the_selectable_years_need_a_session(client: AsyncClient):
    assert (await client.get("/api/v1/withdrawal/years")).status_code == 401


async def test_the_settings_say_what_each_default_multiplier_does(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    r = await logged_in_client.get(SETTINGS)

    assert r.json()["effects"] == {
        "overpriced": {"kind": "more", "percent": 50},
        "on_price": {"kind": "less", "percent": 25},
        "underpriced": {"kind": "never", "percent": 100},
    }


async def test_a_saved_multiplier_of_one_sells_the_base_amount(
    logged_in_client: AsyncClient, engine: AsyncEngine
):
    scaling = {"overpriced": "2.25", "on_price": "1", "underpriced": "0.1"}

    r = await logged_in_client.put(SETTINGS, json={"scaling": scaling})

    assert r.json()["effects"] == {
        "overpriced": {"kind": "more", "percent": 125},
        "on_price": {"kind": "base", "percent": 0},
        "underpriced": {"kind": "less", "percent": 90},
    }
