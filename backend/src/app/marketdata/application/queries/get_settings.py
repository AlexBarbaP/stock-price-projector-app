"""Query: the owner's market data settings."""

from app.marketdata.application.ports.outbound.settings import MarketDataSettingsReader
from app.marketdata.domain.settings import MarketDataSettings


class GetMarketDataSettings:
    def __init__(self, reader: MarketDataSettingsReader) -> None:
        self._reader = reader

    async def __call__(self) -> MarketDataSettings:
        return await self._reader.get()
