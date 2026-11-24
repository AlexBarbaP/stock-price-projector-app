"""Outbound port: tell the rest of the system the provider is unavailable (ticket 08)."""

from typing import Protocol

from app.marketdata.application.errors import ProviderUnavailableError


class ProviderNotices(Protocol):
    async def unavailable(self, error: ProviderUnavailableError) -> None:
        """Publish `ProviderUnavailable` when `error.announce` is set; otherwise do nothing."""
        ...
