"""SQLAlchemy `ValuationSettingsRepository` on the caller's session.

The sections are stored as one JSON document next to the version; a missing row reads as the
defaults (version 0).
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.valuation.adapters.outbound.tables import ValuationSettingsRow
from app.valuation.application.errors import StaleSettingsError
from app.valuation.domain.analysis_period import PeriodPreset, PeriodSuggestionRule
from app.valuation.domain.consensus import ModelWeights
from app.valuation.domain.model_result import ModelId
from app.valuation.domain.models.monte_carlo import MonteCarloParams
from app.valuation.domain.models.record_high import RecordHighParams
from app.valuation.domain.models.technical import TechnicalParams
from app.valuation.domain.models.trend_channel import TrendChannelParams
from app.valuation.domain.target_source import Consensus, DefaultModel
from app.valuation.domain.valuation import LabelThresholds
from app.valuation.domain.valuation_settings import ModelParameters, ValuationSettings


def to_document(settings: ValuationSettings) -> dict[str, Any]:
    source = settings.target_source
    tech = settings.parameters.technical
    rule = settings.period_rule
    return {
        "target_source": source.model_id.value if isinstance(source, DefaultModel) else None,
        "weights": {m.value: str(settings.weights.of(m)) for m in ModelId},
        "thresholds": {"lower": settings.thresholds.lower, "upper": settings.thresholds.upper},
        "parameters": {
            "trend_channel_k": settings.parameters.trend_channel.k,
            "monte_carlo_paths": settings.parameters.monte_carlo.paths,
            "technical": {
                "bollinger_length": tech.bollinger_length,
                "bollinger_width": tech.bollinger_width,
                "rsi_length": tech.rsi_length,
                "moving_average_length": tech.moving_average_length,
            },
        },
        "period_rule": {
            "steps": [[days, preset.value] for days, preset in rule.steps],
            "longer": rule.longer.value,
        },
        "min_points": {m.value: n for m, n in settings.min_points.items()},
    }


def from_document(document: dict[str, Any], version: int) -> ValuationSettings:
    chosen = document["target_source"]
    params = document["parameters"]
    rule = document["period_rule"]
    return ValuationSettings(
        target_source=Consensus() if chosen is None else DefaultModel(ModelId(chosen)),
        weights=ModelWeights({ModelId(m): Decimal(str(w)) for m, w in document["weights"].items()}),
        thresholds=LabelThresholds(**document["thresholds"]),
        parameters=ModelParameters(
            trend_channel=TrendChannelParams(k=params["trend_channel_k"]),
            monte_carlo=MonteCarloParams(paths=params["monte_carlo_paths"]),
            record_high=RecordHighParams(),
            technical=TechnicalParams(**params["technical"]),
        ),
        period_rule=PeriodSuggestionRule(
            steps=tuple((float(days), PeriodPreset(p)) for days, p in rule["steps"]),
            longer=PeriodPreset(rule["longer"]),
        ),
        min_points={ModelId(m): n for m, n in document["min_points"].items()},
        settings_version=version,
    )


class SqlValuationSettingsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self) -> ValuationSettings:
        row = (await self._session.execute(select(ValuationSettingsRow))).scalar_one_or_none()
        if row is None:
            return ValuationSettings()
        return from_document(row.document, row.settings_version)

    async def save(self, settings: ValuationSettings) -> None:
        """Writes only on top of the previous version: the row's lock makes a second writer of
        the same version wait, then match no row."""
        version = settings.settings_version
        document = to_document(settings)
        if version == 1:
            stmt = (
                insert(ValuationSettingsRow)
                .values(id=True, settings_version=version, document=document)
                .on_conflict_do_nothing(index_elements=[ValuationSettingsRow.id])
            )
        else:
            stmt = (
                update(ValuationSettingsRow)
                .where(ValuationSettingsRow.settings_version == version - 1)
                .values(settings_version=version, document=document)
            )
        written = (await self._session.execute(stmt.returning(ValuationSettingsRow.id))).first()
        if written is None:
            raise StaleSettingsError
