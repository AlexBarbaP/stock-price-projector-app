"""Outbound port: tell the rest of the system the provider is unavailable (ticket 08)."""

from datetime import datetime
from typing import Protocol

from app.marketdata.application.errors import UnavailableReason


class ProviderNotices(Protocol):
    async def unavailable(self, reason: UnavailableReason, until: datetime | None) -> None:
        """Publish `ProviderUnavailable`: the caller decides when (once per outage)."""
        ...
