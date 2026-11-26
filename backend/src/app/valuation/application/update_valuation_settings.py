"""Command: update the valuation settings and publish `ValuationSettingsChanged`."""

from __future__ import annotations

from typing import Unpack

from app.ports.events import EventPublisher
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.valuation.application.api import ValuationSettingsChanged
from app.valuation.application.errors import StaleSettingsError
from app.valuation.application.ports.outbound.valuation_settings_repository import (
    ValuationSettingsRepository,
)
from app.valuation.domain.valuation_settings import Sections, ValuationSettings


class UpdateValuationSettings:
    def __init__(
        self,
        settings: ValuationSettingsRepository,
        events: EventPublisher,
        clock: Clock,
        ids: IdGenerator,
    ) -> None:
        self._settings = settings
        self._events = events
        self._clock = clock
        self._ids = ids

    async def __call__(
        self, *, expected_version: int | None = None, **sections: Unpack[Sections]
    ) -> ValuationSettings:
        """Saves and publishes in the caller's transaction; a change to nothing does neither.

        `expected_version` is the version the caller's edit started from; None skips the check.
        Raises `InvalidValueError` when the result breaks an invariant and `StaleSettingsError`
        when the stored version moved on."""
        current = await self._settings.get()
        if expected_version is not None and expected_version != current.settings_version:
            raise StaleSettingsError
        update = current.update(**sections)
        if not update.changed:
            return update.settings
        await self._settings.save(update.settings)
        await self._events.publish(
            ValuationSettingsChanged(
                event_id=self._ids.new_id(),
                occurred_at=self._clock.now(),
                settings_version=update.settings.settings_version,
                changed=update.changed,
            )
        )
        return update.settings
