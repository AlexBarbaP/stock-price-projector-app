"""SQLAlchemy `ProjectionCache` on the caller's session: one JSONB row per model result.

The primary key is the cache key. There is no eviction; a result version bump orphans old rows.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

from sqlalchemy import select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.valuation.adapters.outbound.tables import ProjectionCacheRow
from app.valuation.domain.model_result import ModelId, ModelResult, ModelWarning, WarningKind
from app.valuation.domain.projection_cache import ModelCacheKey
from app.valuation.domain.valuation import TargetPrices


def to_payload(result: ModelResult) -> dict[str, Any]:
    targets = result.targets
    return {
        "targets": None if targets is None else [targets.low, targets.fair, targets.high],
        "score": result.score,
        "no_value_reason": result.no_value_reason,
        "warnings": [[w.kind.value, w.have, w.need] for w in result.warnings],
        "touch_probability": result.touch_probability,
    }


def from_payload(model: ModelId, payload: dict[str, Any]) -> ModelResult:
    targets = payload["targets"]
    return ModelResult(
        model=model,
        targets=None if targets is None else TargetPrices(*targets),
        score=payload["score"],
        no_value_reason=payload["no_value_reason"],
        warnings=tuple(
            ModelWarning(WarningKind(k), model, have, need) for k, have, need in payload["warnings"]
        ),
        touch_probability=payload["touch_probability"],
    )


class SqlProjectionCache:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_many(self, keys: Sequence[ModelCacheKey]) -> Mapping[ModelId, ModelResult]:
        if not keys:
            return {}
        first = keys[0]
        if any(
            replace(k, model=first.model, parameters_hash="")
            != replace(first, model=first.model, parameters_hash="")
            for k in keys
        ):
            raise ValueError("get_many reads the models of one Symbol, period, window and date")
        row = ProjectionCacheRow
        rows = await self._session.execute(
            select(row.model, row.payload).where(
                row.symbol_id == first.symbol_id.value,
                row.analysis_period == first.period,
                row.sell_window == first.window,
                row.last_price_date == first.last_price_date,
                row.result_version == first.result_version,
                tuple_(row.model, row.parameters_hash).in_(
                    [(k.model.value, k.parameters_hash) for k in keys]
                ),
            )
        )
        return {ModelId(m): from_payload(ModelId(m), payload) for m, payload in rows.all()}

    async def put_many(self, entries: Mapping[ModelCacheKey, ModelResult]) -> None:
        if not entries:
            return
        values = [
            {
                "symbol_id": k.symbol_id.value,
                "model": k.model.value,
                "analysis_period": k.period,
                "sell_window": k.window,
                "parameters_hash": k.parameters_hash,
                "last_price_date": k.last_price_date,
                "result_version": k.result_version,
                "payload": to_payload(result),
            }
            for k, result in entries.items()
        ]
        await self._session.execute(
            insert(ProjectionCacheRow).values(values).on_conflict_do_nothing()
        )
