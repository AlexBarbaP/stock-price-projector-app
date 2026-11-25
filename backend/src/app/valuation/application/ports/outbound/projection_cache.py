"""Outbound port: cached projections, keyed on everything a projection depends on."""

from typing import Protocol

from app.valuation.application.results import Projection


class ProjectionCache(Protocol):
    async def get(self, key: str) -> Projection | None: ...

    async def put(self, key: str, projection: Projection) -> None: ...
