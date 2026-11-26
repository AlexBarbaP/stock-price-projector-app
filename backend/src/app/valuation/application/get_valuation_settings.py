"""Query: the current valuation settings (the defaults until the first save)."""

from app.valuation.application.ports.outbound.valuation_settings_repository import (
    ValuationSettingsReader,
)
from app.valuation.application.results import ValuationSettingsView


class GetValuationSettings:
    def __init__(self, settings: ValuationSettingsReader) -> None:
        self._settings = settings

    async def __call__(self) -> ValuationSettingsView:
        return ValuationSettingsView.of(await self._settings.get())
