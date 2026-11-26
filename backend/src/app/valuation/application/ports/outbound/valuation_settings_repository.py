"""Outbound ports: reading and storing the valuation settings."""

from typing import Protocol

from app.valuation.domain.valuation_settings import ValuationSettings


class ValuationSettingsReader(Protocol):
    async def get(self) -> ValuationSettings:
        """The stored settings, or the defaults (version 0) before the first save."""
        ...


class ValuationSettingsRepository(ValuationSettingsReader, Protocol):
    async def save(self, settings: ValuationSettings) -> None:
        """Store settings whose version is the stored one plus one (1 before the first save).

        Raises `StaleSettingsError` when another writer got there first."""
        ...
