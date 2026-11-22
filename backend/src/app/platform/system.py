"""Health probes and the system-status resource."""

from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from app.platform.database import database_is_ready

health_router = APIRouter(include_in_schema=False)
system_router = APIRouter(prefix="/api/v1/system", tags=["system"])


class SystemStatus(BaseModel):
    status: Literal["ok"]
    database: Literal["ready", "unavailable"]


async def _db_ready(request: Request) -> bool:
    return await database_is_ready(
        request.app.state.engine, request.app.state.settings.db_ready_timeout_seconds
    )


@health_router.get("/health/live")
async def live() -> dict[str, str]:
    return {"status": "ok"}


@health_router.get("/health/ready")
async def ready(request: Request, response: Response) -> dict[str, str]:
    if await _db_ready(request):
        return {"status": "ready"}
    response.status_code = 503
    return {"status": "unavailable"}


@system_router.get("/status", operation_id="getSystemStatus")
async def system_status(request: Request) -> SystemStatus:
    ok = await _db_ready(request)
    return SystemStatus(status="ok", database="ready" if ok else "unavailable")
