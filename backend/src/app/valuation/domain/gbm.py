"""Geometric Brownian motion: drift and volatility from log returns, and seeded path simulation.

One primitive serves the Monte Carlo model (daily steps, no withdrawals) and the published
`simulate_gbm` (monthly steps with a withdrawal after each step). Each step multiplies the
value by e^(drift + volatility * Z), Z standard normal, so `drift` is the mean log return per
step (it already holds the -sigma^2/2 term). The generator is injected; the domain never seeds
one.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from app.shared_kernel.errors import InvalidValueError

# The most paths `simulate_gbm` may run. The Monte Carlo model and its settings cap lower (50,000).
MAX_PATHS = 100_000
# A log-return spread below this is rounding noise from an exact exponential: no volatility.
VOLATILITY_TOLERANCE = 1e-9
# Steps drawn at once: bounds memory to _BLOCK x paths floats. Draws run in C order, so the
# stream (and every result) is the same whatever the block size.
_BLOCK = 64


@dataclass(frozen=True, slots=True)
class GbmEstimate:
    """Per-step drift (mean log return) and volatility (population std of log returns)."""

    drift: float
    volatility: float


def estimate_gbm(values: NDArray[np.float64]) -> GbmEstimate:
    """Drift and volatility from the log returns of `values` (at least 2, all > 0)."""
    if len(values) < 2 or not bool(np.all(values > 0)):
        raise InvalidValueError("estimating drift and volatility needs 2 or more values > 0")
    returns = np.diff(np.log(values))
    volatility = float(returns.std())
    return GbmEstimate(
        drift=float(returns.mean()),
        volatility=0.0 if volatility < VOLATILITY_TOLERANCE else volatility,
    )


@dataclass(frozen=True, slots=True, eq=False)
class GbmPaths:
    """Per path: the terminal value, the highest value after any step, and the steps paid.

    `steps_paid` counts the steps whose value before the withdrawal covered it in full; the
    first step that falls short ends the path (its value is floored at 0 and stays there).
    """

    terminal: NDArray[np.float64]
    maximum: NDArray[np.float64]
    steps_paid: NDArray[np.int64]
    recorded: NDArray[np.float64] | None = None
    """With `record_every` k: row i is every path's value after step i x k (row 0 the start),
    over the full multiples of k within the steps; None without it."""


def simulate_gbm_paths(
    start: float,
    drift: float,
    volatility: float,
    steps: int,
    paths: int,
    rng: np.random.Generator,
    withdrawals: float | None = None,
    record_every: int | None = None,
) -> GbmPaths:
    """`paths` GBM paths of `steps` steps from `start`; `withdrawals` is taken after each step.
    With withdrawals, `record_every` keeps every path's value after each k-th step (it draws
    nothing, so the results are the same with or without it)."""
    if not start > 0 or steps < 1 or paths < 1 or volatility < 0:
        raise InvalidValueError("a GBM simulation needs start > 0, steps, paths and volatility")
    if withdrawals is not None and withdrawals < 0:
        raise InvalidValueError("a withdrawal cannot be negative")
    if record_every is not None and (record_every < 1 or withdrawals is None):
        raise InvalidValueError("recording needs withdrawals and a step count >= 1")
    value = np.full(paths, start, dtype=np.float64)
    maximum = np.zeros(paths, dtype=np.float64)
    paid = np.zeros(paths, dtype=np.int64)
    recorded = [value] if record_every is not None else None
    step = 0
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        for first in range(0, steps, _BLOCK):
            block = min(_BLOCK, steps - first)
            growth = drift + volatility * rng.standard_normal((block, paths))
            if withdrawals is None:
                levels = value * np.exp(np.cumsum(growth, axis=0))
                value = levels[-1]
                maximum = np.maximum(maximum, levels.max(axis=0))
                paid += block
                continue
            for log_step in growth:
                before = value * np.exp(log_step)
                covered = before >= withdrawals
                paid += covered
                value = np.where(covered, before - withdrawals, 0.0)
                maximum = np.maximum(maximum, value)
                step += 1
                if recorded is not None and record_every is not None and step % record_every == 0:
                    recorded.append(value)
    return GbmPaths(
        terminal=value,
        maximum=maximum,
        steps_paid=paid,
        recorded=None if recorded is None else np.stack(recorded),
    )
