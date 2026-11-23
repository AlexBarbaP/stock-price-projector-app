"""Seam 1: changing the password over HTTP against the Postgres container."""

from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

PROBLEM = "application/problem+json"
OLD = "old-" + "fake-password-1"
NEW = "new-" + "fake-password-2"
IDENTIFIER = "owner@example.com"
REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
SESSION = "/api/v1/auth/session"
PASSWORD = "/api/v1/auth/password"


@pytest.fixture
async def other(app: FastAPI) -> AsyncIterator[AsyncClient]:
    """A second browser on the same app."""
    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="https://test",
    ) as c:
        yield c


@pytest.fixture
async def registered(api: AsyncClient) -> None:
    r = await api.post(REGISTER, json={"identifier": IDENTIFIER, "password": OLD})
    assert r.status_code == 201


async def log_in(client: AsyncClient, password: str = OLD) -> Response:
    return await client.post(LOGIN, json={"identifier": IDENTIFIER, "password": password})


async def change(client: AsyncClient, current: str, new: str) -> Response:
    return await client.put(PASSWORD, json={"current_password": current, "new_password": new})


async def stored_hash(engine: AsyncEngine) -> str:
    async with engine.connect() as conn:
        return (await conn.execute(text("SELECT password_hash FROM identity.account"))).scalar_one()


async def test_changing_the_password_ends_other_sessions_and_keeps_this_one(
    api: AsyncClient, other: AsyncClient, registered: None
):
    assert (await log_in(api)).status_code == 204
    assert (await log_in(other)).status_code == 204

    r = await change(api, OLD, NEW)

    assert r.status_code == 204
    assert (await other.get(SESSION)).status_code == 401
    assert (await api.get(SESSION)).status_code == 200


async def test_the_old_password_no_longer_logs_in_and_the_new_one_does(
    api: AsyncClient, other: AsyncClient, registered: None
):
    await log_in(api)
    await change(api, OLD, NEW)

    assert (await log_in(other, OLD)).status_code == 401
    assert (await log_in(other, NEW)).status_code == 204


async def test_the_stored_hash_is_a_new_argon2id_hash(
    api: AsyncClient, engine: AsyncEngine, registered: None
):
    before = await stored_hash(engine)
    await log_in(api)

    await change(api, OLD, NEW)

    after = await stored_hash(engine)
    assert after.startswith("$argon2id$")
    assert after != before
    assert NEW not in after


async def test_a_wrong_current_password_is_a_400_problem(api: AsyncClient, registered: None):
    await log_in(api)

    r = await change(api, OLD + "x", NEW)

    assert r.status_code == 400
    assert r.headers["content-type"].startswith(PROBLEM)
    assert r.json()["detail"] == "Current password is incorrect."
    assert (await log_in(api, OLD)).status_code == 204


async def test_a_new_password_breaking_the_policy_is_a_422_problem(
    api: AsyncClient, registered: None
):
    await log_in(api)

    r = await change(api, OLD, "short")

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    [error] = r.json()["errors"]
    assert error["loc"] == ["body", "new_password"]
    assert error["type"] == "password_policy"
    assert "12" in error["msg"]


async def test_changing_the_password_logs_the_event_without_secrets(
    api: AsyncClient, registered: None, capsys: pytest.CaptureFixture[str]
):
    await log_in(api)
    capsys.readouterr()

    await change(api, OLD, NEW)

    out = capsys.readouterr().out
    assert '"auth.password_changed"' in out
    assert OLD not in out
    assert NEW not in out
    assert "$argon2id$" not in out
