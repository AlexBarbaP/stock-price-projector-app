"""Seam 1: login, logout and the session over HTTP against the Postgres container."""

import json
from datetime import timedelta

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.identity.application.tokens import hash_token
from app.platform.clock import FixedClock

PROBLEM = "application/problem+json"
PASSWORD = "plain-" + "text-secret-1"
IDENTIFIER = "Owner@Example.com"
REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
LOGOUT = "/api/v1/auth/logout"
SESSION = "/api/v1/auth/session"
COOKIE = "spp_session"


@pytest.fixture
async def registered(api: AsyncClient) -> None:
    r = await api.post(REGISTER, json={"identifier": IDENTIFIER, "password": PASSWORD})
    assert r.status_code == 201


async def log_in(api: AsyncClient, identifier: str = "owner@example.com") -> Response:
    return await api.post(LOGIN, json={"identifier": identifier, "password": PASSWORD})


async def session_rows(engine: AsyncEngine) -> list[dict[str, object]]:
    async with engine.connect() as conn:
        result = await conn.execute(text("SELECT * FROM identity.session"))
        return [dict(row) for row in result.mappings()]


async def test_login_sets_an_opaque_strict_secure_http_only_cookie(
    api: AsyncClient, engine: AsyncEngine, registered: None
):
    r = await log_in(api)

    assert r.status_code == 204
    cookie = r.headers["set-cookie"]
    attributes = [part.strip().lower() for part in cookie.split(";")]
    assert "httponly" in attributes
    assert "secure" in attributes
    assert "samesite=strict" in attributes
    assert "path=/" in attributes
    assert not any(a.startswith(("max-age", "expires")) for a in attributes)
    token = api.cookies[COOKIE]
    assert len(token) >= 43  # 256 bits, URL-safe base64
    [row] = await session_rows(engine)
    assert row["token_hash"] != token
    assert token not in json.dumps({k: str(v) for k, v in row.items()})


async def test_get_session_returns_the_identifier(api: AsyncClient, registered: None):
    await log_in(api)

    r = await api.get(SESSION)

    assert r.status_code == 200
    assert r.json() == {"identifier": IDENTIFIER}


async def test_wrong_password_and_unknown_identifier_give_the_same_401(
    api: AsyncClient, registered: None
):
    wrong_password = await api.post(
        LOGIN, json={"identifier": "owner@example.com", "password": PASSWORD + "x"}
    )
    unknown = await api.post(LOGIN, json={"identifier": "nobody", "password": PASSWORD})

    for r in (wrong_password, unknown):
        assert r.status_code == 401
        assert r.headers["content-type"].startswith(PROBLEM)
        assert "set-cookie" not in r.headers
    assert wrong_password.json() == unknown.json()
    assert wrong_password.json()["detail"] == "Wrong username or password."


async def test_without_a_session_get_session_is_a_401_problem(api: AsyncClient):
    r = await api.get(SESSION)

    assert r.status_code == 401
    assert r.headers["content-type"].startswith(PROBLEM)
    assert r.json()["detail"] == "Authentication required."


async def test_a_session_idle_for_30_01_is_rejected_and_deleted(
    api: AsyncClient, engine: AsyncEngine, clock: FixedClock, registered: None
):
    await log_in(api)
    clock.advance(timedelta(minutes=30, seconds=1))

    expired = await api.get(SESSION)

    assert expired.status_code == 401
    assert await session_rows(engine) == []
    api.cookies.clear()
    assert expired.json() == (await api.get(SESSION)).json()


async def test_activity_at_29_00_keeps_the_session_alive(
    api: AsyncClient, clock: FixedClock, registered: None
):
    await log_in(api)
    clock.advance(timedelta(minutes=29))
    assert (await api.get(SESSION)).status_code == 200
    clock.advance(timedelta(minutes=29))

    assert (await api.get(SESSION)).status_code == 200


async def test_logout_ends_the_session_and_clears_the_cookie(api: AsyncClient, registered: None):
    await log_in(api)
    old = api.cookies[COOKIE]

    r = await api.post(LOGOUT)

    assert r.status_code == 204
    cookie = r.headers["set-cookie"].lower()
    assert cookie.startswith(f"{COOKIE}=")
    assert "max-age=0" in cookie
    assert COOKIE not in api.cookies
    api.cookies.set(COOKIE, old)
    assert (await api.get(SESSION)).status_code == 401


async def test_login_with_an_old_session_replaces_it(
    api: AsyncClient, engine: AsyncEngine, registered: None
):
    await log_in(api)
    old = api.cookies[COOKIE]

    await log_in(api)

    assert api.cookies[COOKIE] != old
    assert len(await session_rows(engine)) == 1


async def test_startup_purges_expired_sessions(
    app: FastAPI, api: AsyncClient, engine: AsyncEngine, clock: FixedClock, registered: None
):
    await log_in(api)
    clock.advance(timedelta(minutes=31))

    async with app.router.lifespan_context(app):
        assert await session_rows(engine) == []


async def test_auth_events_are_logged_without_secrets(
    api: AsyncClient, clock: FixedClock, registered: None, capsys: pytest.CaptureFixture[str]
):
    capsys.readouterr()
    await api.post(LOGIN, json={"identifier": "owner@example.com", "password": "wrong" * 3})
    await log_in(api)
    token = api.cookies[COOKIE]
    await api.post(LOGOUT)
    await log_in(api)
    clock.advance(timedelta(minutes=31))
    await api.get(SESSION)

    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines() if line[:1] == "{"]
    events = [line["event"] for line in lines if line.get("event", "").startswith("auth.")]
    assert events == [
        "auth.login_failed",
        "auth.login_succeeded",
        "auth.logged_out",
        "auth.login_succeeded",
        "auth.session_expired",
    ]
    out = json.dumps(lines).lower()
    for secret in (
        PASSWORD,
        "wrong" * 3,
        token,
        hash_token(token),
        "owner@example.com",
        "$argon2id$",
    ):
        assert secret.lower() not in out


async def test_a_401_without_a_session_cookie_logs_no_expiry(
    api: AsyncClient, registered: None, capsys: pytest.CaptureFixture[str]
):
    capsys.readouterr()
    r = await api.get(SESSION)

    assert r.status_code == 401
    out = capsys.readouterr().out
    assert "auth.session_expired" not in out


async def test_the_compute_pool_shuts_down_when_the_app_stops(migrated_app: FastAPI):
    async with migrated_app.router.lifespan_context(migrated_app):
        assert await migrated_app.state.compute.run(len, "abc") == 3

    with pytest.raises(RuntimeError):
        await migrated_app.state.compute.run(len, "abc")
