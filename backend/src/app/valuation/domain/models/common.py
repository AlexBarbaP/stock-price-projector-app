"""Pieces the four models share: the too-few-data warning and the float-range check."""

from __future__ import annotations

from app.valuation.domain.model_result import ModelId, ModelWarning

# Keep e^x well inside the float range so a target stays finite and above 0.
LOG_LIMIT = 700.0


def too_few_data(model: ModelId, have: int, min_points: int) -> tuple[ModelWarning, ...]:
    """The warning when the period holds fewer closes than the model's minimum, else none."""
    if have >= min_points:
        return ()
    return (ModelWarning.too_few_data(model, have=have, need=min_points),)


def logs_in_range(*logs: float) -> bool:
    """True when every log price can be exponentiated into a finite price above 0."""
    return all(-LOG_LIMIT < x < LOG_LIMIT for x in logs)
