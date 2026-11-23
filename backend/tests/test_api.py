import json

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.platform.app_factory import create_app
from app.platform.settings import Settings
from app.platform.system import get_readiness_checker

PROBLEM = "application/problem+json"


async def test_live(client: AsyncClient):
    r = await client.get("/health/live")
    assert r.status_code == 200


async def test_ready_ok(client: AsyncClient):
    r = await client.get("/health/ready")
    assert r.status_code == 200


async def test_ready_fails_when_db_unreachable(broken_db_client: AsyncClient):
    r = await broken_db_client.get("/health/ready")
    assert r.status_code == 503
    assert (await broken_db_client.get("/health/live")).status_code == 200


async def test_status_ready(logged_in_client: AsyncClient):
    r = await logged_in_client.get("/api/v1/system/status")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ready"}


async def test_status_db_unavailable_still_200(
    migrated_app: FastAPI, logged_in_client: AsyncClient
):
    # The session check needs the database, so only the readiness check reports it down.
    async def unavailable() -> bool:
        return False

    migrated_app.dependency_overrides[get_readiness_checker] = lambda: unavailable
    r = await logged_in_client.get("/api/v1/system/status")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "unavailable"}


async def test_status_without_a_session_is_a_401(client: AsyncClient):
    r = await client.get("/api/v1/system/status")
    assert r.status_code == 401
    assert r.headers["content-type"].startswith(PROBLEM)


async def test_openapi_has_status_not_health(client: AsyncClient):
    spec = (await client.get("/openapi.json")).json()
    assert "/api/v1/system/status" in spec["paths"]
    assert not any(p.startswith("/health") for p in spec["paths"])


async def test_unknown_route_problem(client: AsyncClient):
    r = await client.get("/api/v1/nope")
    assert r.status_code == 404
    assert r.headers["content-type"].startswith(PROBLEM)
    body = r.json()
    assert body["status"] == 404 and body["instance"] == "/api/v1/nope"
    assert {"type", "title", "detail"} <= body.keys()


async def test_method_not_allowed_problem(client: AsyncClient):
    r = await client.post("/api/v1/system/status")
    assert r.status_code == 405
    assert r.headers["content-type"].startswith(PROBLEM)
    assert r.json()["status"] == 405


async def test_validation_problem():
    from fastapi import APIRouter

    app = create_app(
        Settings(db_password="test", database_url="postgresql+asyncpg://x:y@127.0.0.1:1/z")
    )
    router = APIRouter()

    @router.get("/api/v1/_probe")
    async def probe(limit: int) -> dict[str, int]:
        return {"limit": limit}

    app.include_router(router)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.get("/api/v1/_probe?limit=abc")
    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    body = r.json()
    assert body["status"] == 422
    assert body["errors"] and "limit" in json.dumps(body["errors"])


async def test_unhandled_exception_hides_internals():
    app: FastAPI = create_app(
        Settings(db_password="test", database_url="postgresql+asyncpg://x:y@127.0.0.1:1/z")
    )

    @app.get("/api/v1/_boom")
    async def boom() -> None:
        raise RuntimeError("secret-internal-detail")

    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://t"
    ) as c:
        r = await c.get("/api/v1/_boom")
    assert r.status_code == 500
    assert r.headers["content-type"].startswith(PROBLEM)
    assert "secret-internal-detail" not in r.text
    assert "Traceback" not in r.text
