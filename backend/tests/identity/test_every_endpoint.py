"""Seam 1: every `/api/v1` operation outside `PUBLIC_OPERATIONS` needs a live session.

The test walks the app's own OpenAPI document, so a new endpoint is covered the moment it
exists, with no change here.
"""

import re
from typing import Any

from fastapi import APIRouter, FastAPI
from httpx import AsyncClient

from app.identity.adapters.inbound.http import PUBLIC_OPERATIONS
from app.platform.app_factory import api_v1_router

PROBLEM = "application/problem+json"
METHODS = {"get", "put", "post", "delete", "patch", "head", "options", "trace"}
# Fits a UUID, an integer-free string and most path parameter types well enough to route.
PLACEHOLDER = "00000000-0000-0000-0000-000000000000"
AUTHENTICATION_REQUIRED = "Authentication required."


def operations(app: FastAPI) -> list[tuple[str, str, str]]:
    """(operation ID, method, path with placeholders) for every operation in the document."""
    spec: dict[str, Any] = app.openapi()
    found: list[tuple[str, str, str]] = []
    for path, item in spec["paths"].items():
        concrete = re.sub(r"\{[^}]+\}", PLACEHOLDER, path)
        for method, op in item.items():
            if method in METHODS:
                found.append((op["operationId"], method.upper(), concrete))
    return found


def assert_authentication_required(r: Any, label: str) -> None:
    assert r.status_code == 401, f"{label} answered {r.status_code} without a session"
    assert r.headers["content-type"].startswith(PROBLEM), label
    body = r.json()
    assert body["status"] == 401, label
    assert body["detail"] == AUTHENTICATION_REQUIRED, label


async def test_every_operation_outside_the_allowlist_needs_a_session(
    app: FastAPI, api: AsyncClient
):
    protected = [op for op in operations(app) if op[0] not in PUBLIC_OPERATIONS]
    assert protected, "expected protected operations"

    for operation_id, method, path in protected:
        r = await api.request(method, path)
        assert_authentication_required(r, f"{operation_id} ({method} {path})")


async def test_an_unknown_cookie_gets_the_same_401_as_none(app: FastAPI, api: AsyncClient):
    without = await api.get("/api/v1/system/status")
    api.cookies.set("spp_session", "not-a-live-session")
    unknown = await api.get("/api/v1/system/status")

    assert unknown.status_code == 401
    assert unknown.json() == without.json()


async def test_every_allowlisted_operation_exists(app: FastAPI):
    operation_ids = {op[0] for op in operations(app)}

    assert not PUBLIC_OPERATIONS - operation_ids, "stale allowlist entries"


async def test_health_probes_stay_unauthenticated_and_undocumented(app: FastAPI, api: AsyncClient):
    paths = app.openapi()["paths"]

    assert not any(p.startswith("/health") for p in paths)
    assert (await api.get("/health/live")).status_code == 200
    assert (await api.get("/health/ready")).status_code == 200


async def test_a_router_mounted_on_api_v1_is_protected_without_opting_in(
    app: FastAPI, api: AsyncClient
):
    planted = APIRouter(prefix="/planted")

    @planted.get("/thing")
    async def get_planted_thing() -> dict[str, str]:  # pyright: ignore[reportUnusedFunction]
        return {"leaked": "yes"}

    app.include_router(api_v1_router(planted))

    r = await api.get("/api/v1/planted/thing")

    assert_authentication_required(r, "planted router")
