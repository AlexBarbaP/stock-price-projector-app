"""Test support: durations that timing tests report in the pytest terminal summary.

A timing test calls `report(label, seconds, budget)`; `tests/conftest.py` prints every line at
the end of the run, so `make check` and the gate's backend-tests log show the measured time.
"""

import time
from collections.abc import Awaitable, Callable

ATTEMPTS = 3
EXTRA_ATTEMPTS = 4

_lines: list[str] = []


def report(label: str, seconds: float, budget: float) -> None:
    _lines.append(f"{label}: {seconds:.3f} s (budget {budget:.2f} s)")


def reported() -> tuple[str, ...]:
    return tuple(_lines)


async def time_call[T](call: Callable[[], Awaitable[T]], budget: float) -> tuple[T, float]:
    """Best wall-clock time of `ATTEMPTS` runs, extended by `EXTRA_ATTEMPTS` while over budget."""
    best = float("inf")
    result: T | None = None
    for attempt in range(ATTEMPTS + EXTRA_ATTEMPTS):
        if attempt >= ATTEMPTS and best < budget:
            break
        started = time.perf_counter()
        result = await call()
        best = min(best, time.perf_counter() - started)
    assert result is not None
    return result, best
