"""Outbound port: the Longevity projection a refresh runs at a target."""

from typing import Protocol

from app.shared_kernel.money import Money
from app.withdrawal.application.longevity_results import LongevityProjection


class LongevityProjector(Protocol):
    async def at(self, target: Money, *, what_if: bool = False) -> LongevityProjection: ...
