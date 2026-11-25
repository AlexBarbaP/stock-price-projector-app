"""Outbound port: the valuation settings."""

from typing import Protocol

from app.valuation.domain.valuation_settings import ValuationSettings


class ValuationSettingsRepository(Protocol):
    async def get(self) -> ValuationSettings: ...
