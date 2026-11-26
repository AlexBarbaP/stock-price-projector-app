"""One structured metrics line for a step of the daily recalculation chain (spec 12).

A step is a handler pass of the `valuation`, `withdrawal` or `notifications` module. Its line
carries the step name, the daily job's correlation ID (from the event), the duration and counts;
never an amount, price or quantity (Grill Decision 17). Fields are restricted to counts, flags,
dates and names. The annotation does not stop a caller passing a money amount as an int or str;
the whole-chain test scans every line's keys and values for amounts.
"""

import time
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date
from uuid import UUID

import structlog

log = structlog.get_logger("daily_chain")

type MetricValue = int | bool | str | date | None


class StepMetrics:
    """The fields a step fills in while it runs."""

    def __init__(self) -> None:
        self.fields: dict[str, MetricValue] = {}

    def set(self, **fields: MetricValue) -> None:
        self.fields.update(fields)


@contextmanager
def step_metrics(
    step: str, correlation_id: UUID | None, **fields: MetricValue
) -> Generator[StepMetrics]:
    """Log `chain_step` when the block finishes without raising (a failure is logged by the
    dispatcher). `correlation_id` is the daily job run's ID, None for a settings rerun."""
    metrics = StepMetrics()
    metrics.set(**fields)
    started = time.perf_counter()
    yield metrics
    log.info(
        "chain_step",
        step=step,
        correlation_id=None if correlation_id is None else str(correlation_id),
        duration_ms=round((time.perf_counter() - started) * 1000),
        **{k: v.isoformat() if isinstance(v, date) else v for k, v in metrics.fields.items()},
    )
