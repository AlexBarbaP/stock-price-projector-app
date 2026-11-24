"""Command: replace the owner's market data settings."""

from app.marketdata.application.ports.outbound.settings import MarketDataSettingsRepository
from app.marketdata.domain.settings import MarketDataSettings


class UpdateMarketDataSettings:
    def __init__(self, settings: MarketDataSettingsRepository) -> None:
        self._settings = settings

    async def __call__(self, settings: MarketDataSettings) -> MarketDataSettings:
        """`settings` is already valid (its constructor enforces the invariants)."""
        await self._settings.save(settings)
        return settings
