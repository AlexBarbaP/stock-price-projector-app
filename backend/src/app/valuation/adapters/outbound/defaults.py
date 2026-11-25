"""In-code defaults until the settings and cache tickets (09 and 10) add the real adapters."""

from __future__ import annotations

from app.valuation.application.results import Projection
from app.valuation.domain.valuation_settings import ValuationSettings


class DefaultValuationSettings:
    """`ValuationSettingsRepository`: always the default settings."""

    async def get(self) -> ValuationSettings:
        return ValuationSettings()


class NoProjectionCache:
    """`ProjectionCache` that never keeps anything."""

    async def get(self, key: str) -> Projection | None:
        return None

    async def put(self, key: str, projection: Projection) -> None:
        return None
