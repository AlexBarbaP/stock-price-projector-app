"""Compute executor port: runs pure, CPU-bound work (the valuation models, the GBM) off the
event loop, so requests are served while it computes. Adapters live in `app.platform.compute`.

Only pure computation goes through it: database work and the unit of work stay on the loop.
"""

from collections.abc import Callable
from typing import Protocol


class ComputeExecutor(Protocol):
    async def run[**P, R](self, fn: Callable[P, R], /, *args: P.args, **kwargs: P.kwargs) -> R:
        """`fn(*args, **kwargs)`, awaited without blocking the event loop; its exception is
        raised here."""
        ...
