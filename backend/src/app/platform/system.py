"""Health probes and the system-status resource."""

from collections.abc import Awaitable, Callable
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel

from app.platform.database import database_is_ready

health_router = APIRouter(include_in_schema=False)
# Needs a session: mounted on `api_v1` by the composition root.
system_router = APIRouter(prefix="/system", tags=["system"])


class SystemStatus(BaseModel):
    status: Literal["ok"]
    database: Literal["ready", "unavailable"]


ReadinessChecker = Callable[[], Awaitable[bool]]


def get_readiness_checker(request: Request) -> ReadinessChecker:
    """Dependency: a zero-arg async callable that reports whether the database is ready."""
    engine = request.app.state.engine
    timeout = request.app.state.settings.db_ready_timeout_seconds

    async def check() -> bool:
        return await database_is_ready(engine, timeout)

    return check


Readiness = Annotated[ReadinessChecker, Depends(get_readiness_checker)]


@health_router.get("/health/live")
async def live() -> dict[str, str]:
    return {"status": "ok"}


@health_router.get("/health/ready")
async def ready(check: Readiness, response: Response) -> dict[str, str]:
    if await check():
        return {"status": "ready"}
    response.status_code = 503
    return {"status": "unavailable"}


@system_router.get("/status")
async def get_system_status(check: Readiness) -> SystemStatus:
    ok = await check()
    return SystemStatus(status="ok", database="ready" if ok else "unavailable")
