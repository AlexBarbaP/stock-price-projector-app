"""Query and command around the default valuation settings (spec 14 ticket 05)."""

from __future__ import annotations

from app.valuation.application.results import ValuationSettingsView
from app.valuation.application.update_valuation_settings import UpdateValuationSettings
from app.valuation.domain.valuation_settings import ValuationSettings


class GetDefaultValuationSettings:
    """The in-code defaults, whatever is stored (version 0)."""

    def __call__(self) -> ValuationSettingsView:
        return ValuationSettingsView.of(ValuationSettings())


class ResetValuationSettings:
    """Replace every section with its default. Settings already at the defaults change nothing."""

    def __init__(self, update: UpdateValuationSettings) -> None:
        self._update = update

    async def __call__(self) -> ValuationSettings:
        defaults = ValuationSettings()
        return await self._update(
            target_source=defaults.target_source,
            weights=defaults.weights,
            thresholds=defaults.thresholds,
            parameters=defaults.parameters,
            period_rule=defaults.period_rule,
            min_points=defaults.min_points,
        )
