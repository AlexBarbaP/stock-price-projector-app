"""Seam 1: registration over HTTP against the Postgres container."""

import asyncio
import json

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

PROBLEM = "application/problem+json"
PASSWORD = "plain-" + "text-secret-1"
STATUS = "/api/v1/auth/registration"
REGISTER = "/api/v1/auth/register"


async def test_registration_opens_then_closes(api: AsyncClient):
    assert (await api.get(STATUS)).json() == {"open": True, "password_min_length": 12}

    r = await api.post(REGISTER, json={"identifier": "owner@example.com", "password": PASSWORD})
    assert r.status_code == 201
    assert "set-cookie" not in r.headers

    assert (await api.get(STATUS)).json() == {"open": False, "password_min_length": 12}

    again = await api.post(REGISTER, json={"identifier": "other", "password": PASSWORD})
    assert again.status_code == 409
    assert again.headers["content-type"].startswith(PROBLEM)
    body = again.json()
    assert body["status"] == 409
    assert body["detail"] == "Registration is closed: the account already exists."


async def test_a_short_password_is_a_422_problem(api: AsyncClient):
    r = await api.post(REGISTER, json={"identifier": "owner", "password": "x" * 11})

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    body = r.json()
    assert body["errors"] == [
        {
            "loc": ["body", "password"],
            "msg": "Password must be at least 12 characters.",
            "type": "password_policy",
        }
    ]
    assert (await api.get(STATUS)).json() == {"open": True, "password_min_length": 12}


async def test_an_invalid_identifier_is_a_422_problem(api: AsyncClient):
    r = await api.post(REGISTER, json={"identifier": "own er", "password": PASSWORD})

    assert r.status_code == 422
    [error] = r.json()["errors"]
    assert error["loc"] == ["body", "identifier"]
    assert error["type"] == "identifier"


async def test_a_missing_field_is_a_422_problem(api: AsyncClient):
    r = await api.post(REGISTER, json={"identifier": "owner"})
    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    assert "password" in json.dumps(r.json()["errors"])


async def test_the_stored_row_holds_no_plain_text_password(api: AsyncClient, engine: AsyncEngine):
    await api.post(REGISTER, json={"identifier": "Owner@Example.com", "password": PASSWORD})

    async with engine.connect() as conn:
        row = (await conn.execute(text("SELECT * FROM identity.account"))).mappings().one()
    assert PASSWORD not in json.dumps({k: str(v) for k, v in row.items()})
    assert row["password_hash"].startswith("$argon2id$")
    assert row["identifier"] == "Owner@Example.com"
    assert row["normalised_identifier"] == "owner@example.com"


async def test_registered_is_logged_without_secrets_or_identifier(
    api: AsyncClient, capsys: pytest.CaptureFixture[str]
):
    capsys.readouterr()
    await api.post(
        REGISTER,
        json={"identifier": "owner@example.com", "password": PASSWORD},
        headers={"X-Correlation-ID": "cid-register-1"},
    )

    out_lines = capsys.readouterr().out.splitlines()
    lines = [json.loads(line) for line in out_lines if line.startswith("{")]
    [event] = [line for line in lines if line.get("event") == "auth.registered"]
    assert event["correlation_id"] == "cid-register-1"
    out = json.dumps(lines)
    assert PASSWORD not in out
    assert "owner@example.com" not in out
    assert "$argon2id$" not in out


async def test_two_racing_registrations_yield_one_account_and_one_409(
    api: AsyncClient, engine: AsyncEngine
):
    body = {"identifier": "owner@example.com", "password": PASSWORD}

    first, second = await asyncio.gather(
        api.post(REGISTER, json=body), api.post(REGISTER, json=body)
    )

    assert sorted([first.status_code, second.status_code]) == [201, 409]
    async with engine.connect() as conn:
        count = (await conn.execute(text("SELECT count(*) FROM identity.account"))).scalar_one()
    assert count == 1
