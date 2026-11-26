"""Outbound port: Longevity projections kept in process, keyed on their inputs."""

from typing import Protocol

from app.withdrawal.application.longevity_results import LongevityKey, LongevityProjection


class LongevityCache(Protocol):
    def get(self, key: LongevityKey) -> LongevityProjection | None: ...

    def put(self, key: LongevityKey, projection: LongevityProjection) -> None: ...
