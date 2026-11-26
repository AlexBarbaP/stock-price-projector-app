"""Command: update the valuation settings and publish `ValuationSettingsChanged`."""

from __future__ import annotations

from collections.abc import Mapping

from app.ports.events import EventPublisher
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.valuation.application.api import ValuationSettingsChanged
from app.valuation.application.ports.outbound.valuation_settings_repository import (
    ValuationSettingsRepository,
)
from app.valuation.domain.analysis_period import PeriodSuggestionRule
from app.valuation.domain.consensus import ModelWeights
from app.valuation.domain.model_result import ModelId
from app.valuation.domain.target_source import TargetSource
from app.valuation.domain.valuation import LabelThresholds
from app.valuation.domain.valuation_settings import ModelParameters, ValuationSettings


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
        self,
        *,
        target_source: TargetSource | None = None,
        weights: ModelWeights | None = None,
        thresholds: LabelThresholds | None = None,
        parameters: ModelParameters | None = None,
        period_rule: PeriodSuggestionRule | None = None,
        min_points: Mapping[ModelId, int] | None = None,
    ) -> ValuationSettings:
        """Saves and publishes in the caller's transaction; a change to nothing does neither.
        Raises `InvalidValueError` when the result breaks an invariant."""
        update = (await self._settings.get()).update(
            target_source=target_source,
            weights=weights,
            thresholds=thresholds,
            parameters=parameters,
            period_rule=period_rule,
            min_points=min_points,
        )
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
