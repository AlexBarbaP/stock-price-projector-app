"""SQLAlchemy `ProjectionCache` on the caller's session: one JSONB row per model result.

The primary key is the cache key. The only eviction is `prune_older` (the daily precompute);
a result version bump orphans old rows.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date
from typing import Any, cast

from sqlalchemy import CursorResult, and_, delete, or_, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared_kernel.symbol_id import SymbolId
from app.valuation.adapters.outbound.tables import ProjectionCacheRow
from app.valuation.domain.accuracy import (
    DEFAULT_MIN_SAMPLES,
    AccuracyResult,
    Measured,
    NotApplicable,
    NotEnoughHistory,
)
from app.valuation.domain.model_result import ModelId, ModelResult, ModelWarning, WarningKind
from app.valuation.domain.projection_cache import ModelCacheKey
from app.valuation.domain.valuation import TargetPrices


def _accuracy_payload(accuracy: AccuracyResult | None) -> dict[str, Any] | None:
    match accuracy:
        case None:
            return None
        case Measured():
            return {
                "status": "measured",
                "hit_rate": accuracy.hit_rate,
                "median_error": accuracy.median_error,
                "median_abs_error": accuracy.median_abs_error,
                "samples": accuracy.samples,
                "min_samples": accuracy.min_samples,
            }
        case NotEnoughHistory():
            return {
                "status": "not_enough_history",
                "samples": accuracy.samples,
                "min_samples": accuracy.min_samples,
            }
        case NotApplicable():
            return {"status": "not_applicable", "reason": accuracy.reason}


def _accuracy(payload: dict[str, Any] | None) -> AccuracyResult | None:
    if payload is None:
        return None
    status = payload["status"]
    if status == "measured":
        return Measured(
            hit_rate=payload["hit_rate"],
            median_error=payload["median_error"],
            median_abs_error=payload["median_abs_error"],
            samples=payload["samples"],
            min_samples=payload.get("min_samples", DEFAULT_MIN_SAMPLES),
        )
    if status == "not_enough_history":
        return NotEnoughHistory(payload["samples"], payload.get("min_samples", DEFAULT_MIN_SAMPLES))
    return NotApplicable(payload["reason"])


def to_payload(result: ModelResult) -> dict[str, Any]:
    """The result as JSON; `accuracy` is present only when the result carries one."""
    targets = result.targets
    payload: dict[str, Any] = {
        "targets": None if targets is None else [targets.low, targets.fair, targets.high],
        "score": result.score,
        "no_value_reason": result.no_value_reason,
        "warnings": [[w.kind.value, w.have, w.need] for w in result.warnings],
        "touch_probability": result.touch_probability,
    }
    if result.accuracy is not None:
        payload["accuracy"] = _accuracy_payload(result.accuracy)
    return payload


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
        accuracy=_accuracy(payload.get("accuracy")),
    )


_INSERT_CHUNK = 2000  # 8 bind parameters a row stay far under the driver's limit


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

    async def put_many(self, entries: Mapping[ModelCacheKey, ModelResult]) -> int:
        if not entries:
            return 0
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
        inserted = 0
        for start in range(0, len(values), _INSERT_CHUNK):
            result = await self._session.execute(
                insert(ProjectionCacheRow)
                .values(values[start : start + _INSERT_CHUNK])
                .on_conflict_do_nothing()
            )
            inserted += max(cast("CursorResult[Any]", result).rowcount, 0)
        return inserted

    async def prune_older(self, latest: Mapping[SymbolId, date]) -> int:
        if not latest:
            return 0
        row = ProjectionCacheRow
        result = await self._session.execute(
            delete(row).where(
                or_(
                    *(
                        and_(row.symbol_id == symbol_id.value, row.last_price_date < day)
                        for symbol_id, day in latest.items()
                    )
                )
            )
        )
        return max(cast("CursorResult[Any]", result).rowcount, 0)
