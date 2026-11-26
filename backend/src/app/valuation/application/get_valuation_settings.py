"""Query: the current valuation settings (the defaults until the first save)."""

from app.valuation.application.ports.outbound.valuation_settings_repository import (
    ValuationSettingsReader,
)
from app.valuation.domain.valuation_settings import ValuationSettings


class GetValuationSettings:
    def __init__(self, settings: ValuationSettingsReader) -> None:
        self._settings = settings

    async def __call__(self) -> ValuationSettings:
        return await self._settings.get()
