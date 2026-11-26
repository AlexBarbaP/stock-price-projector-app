"""Test support: durations that timing tests report in the pytest terminal summary.

A timing test calls `report(label, seconds, budget)`; `tests/conftest.py` prints every line at
the end of the run, so `make check` and the gate's backend-tests log show the measured time.
"""

_lines: list[str] = []


def report(label: str, seconds: float, budget: float) -> None:
    _lines.append(f"{label}: {seconds:.3f} s (budget {budget:.2f} s)")


def reported() -> tuple[str, ...]:
    return tuple(_lines)
