"""Compute executor adapters. The port is `app.ports.compute.ComputeExecutor`.

Threads, not processes: every model run seeds its own generator from its inputs (ADR 0045), so
a worker thread gives the same results as the loop thread did, and the inputs (price series,
settings) need no pickling. numpy releases the GIL in its array work; for the pure Python parts
the interpreter's switch interval (5 ms) hands the GIL back to the loop, so a request waits
milliseconds, not a whole projection.
"""

import asyncio
import contextvars
import functools
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from app.ports.compute import ComputeExecutor

__all__ = ["ComputeExecutor", "InlineComputeExecutor", "ThreadComputeExecutor"]

MAX_WORKERS = 4
"""Enough for a live projection beside the daily chain's work, which runs one call at a time."""

# One process-wide pool, as for the Yahoo calls: its own workers, so model work never queues
# behind (or starves) other `to_thread` users.
_POOL = ThreadPoolExecutor(max_workers=MAX_WORKERS, thread_name_prefix="model-compute")


class ThreadComputeExecutor:
    """Production adapter: a dedicated thread pool; the caller's context variables are copied in
    (as `asyncio.to_thread` does)."""

    async def run[**P, R](self, fn: Callable[P, R], /, *args: P.args, **kwargs: P.kwargs) -> R:
        call = functools.partial(contextvars.copy_context().run, fn, *args, **kwargs)
        return await asyncio.get_running_loop().run_in_executor(_POOL, call)


class InlineComputeExecutor:
    """Test fake: runs `fn` in place, on the calling thread."""

    async def run[**P, R](self, fn: Callable[P, R], /, *args: P.args, **kwargs: P.kwargs) -> R:
        return fn(*args, **kwargs)
