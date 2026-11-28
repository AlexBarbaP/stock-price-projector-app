# 0054. Pure model work runs in a compute executor

- **Status:** accepted
- **Date:** 2026-11-26

## Context

The valuation models, the GBM and the longevity value series are CPU-bound. Run on the event loop, they stalled it: up to 0.2 s per daily job, and 0.81 s for a 50,000-path projection, during which no request was served (spec 12, ticket 10). ADR 0047 first yielded with `sleep(0)` between projections and left an executor as a leftover. Related: [0045](0045-monte-carlo-generator-and-seeding.md), [0047](0047-projection-cache-key-and-payload.md), [0053](0053-daily-recalculation-chain.md).

## Decision

**A port and two adapters.** `ComputeExecutor` (`app/ports/compute.py`) has one method, `run(fn, *args, **kwargs)`, awaited without blocking the loop. `ThreadComputeExecutor` (`app/platform/compute.py`) runs it in a dedicated pool of 4 worker threads, separate from the Yahoo pool and from `asyncio.to_thread`; the caller's context variables are copied in. `InlineComputeExecutor` runs `fn` in place and is the test fake. The composition root injects it (`app.state.compute`).

**Only pure model computation is offloaded.** One call per projection (missed models, consensus, target source, accuracy backtests), per label day (all its Symbols), per window-valuation batch, per GBM run and per longevity combined value series. Database access, the unit of work, caches, the label board and events stay on the loop, so the async session is never shared with a thread. Nothing passed to a worker is mutated meanwhile.

**Threads, not processes.** Every model run seeds its own generator from its inputs (ADR 0045), so a worker thread gives the same seeded results as the loop did, and the inputs need no pickling. numpy releases the GIL in array work, and the interpreter's 5 ms switch interval hands it back to the loop in pure Python parts.

## Consequences

- Loop stalls drop to about 6 ms; requests stay responsive during the daily chain. A test (`backend/tests/daily_chain/test_model_work_off_loop.py`) fails if a model runs on the loop thread.
- The pool is module-level and not shut down on stop; at exit the interpreter waits for a running projection (up to about 1 s at 50,000 paths). The work is pure, so this is harmless.
- P1 timing tests now include the thread hop, so they still measure end-to-end time.
- The precompute still writes the cache in one `put_many` inside the dispatcher transaction. A live request inserting the same key can wait for that commit: measured 2.9 ms on the whole chain, accepted.
- New cross-cutting code that needs heavy pure computation uses the port instead of `to_thread`. A process pool stays possible behind the same port.

## Update 2026-11-28 (spec 13 ticket 10): the executor owns its pool

The consequence "the pool is module-level and not shut down on stop" no longer holds. Each `ThreadComputeExecutor` creates its own pool of 4 workers and has a `shutdown()` that waits for running work and then refuses new work (`run` raises `RuntimeError`). The composition root builds one executor per app, so there is one pool per app, and the lifespan shuts it down after the scheduler and the dispatcher have stopped (so no handler can submit to a closed pool), before the engine is disposed. A model call already running in a worker finishes first.
