"""Outbound ports: the owner's market data settings (one row)."""

from typing import Protocol

from app.marketdata.domain.settings import MarketDataSettings


class MarketDataSettingsReader(Protocol):
    async def get(self) -> MarketDataSettings:
        """The stored settings, or the defaults when none were saved."""
        ...


class MarketDataSettingsRepository(MarketDataSettingsReader, Protocol):
    async def save(self, settings: MarketDataSettings) -> None: ...
