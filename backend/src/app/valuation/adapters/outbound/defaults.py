"""In-code `ProjectionCache` until ticket 10 adds the real one."""

from __future__ import annotations

from app.valuation.application.results import Projection


class NoProjectionCache:
    """`ProjectionCache` that never keeps anything."""

    async def get(self, key: str) -> Projection | None:
        return None

    async def put(self, key: str, projection: Projection) -> None:
        return None
