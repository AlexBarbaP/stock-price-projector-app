# 12-10 Model work off the event loop (cleanup)

Built from spec 12 leftovers (items n7, n10, n31). Backend: valuation, withdrawal, platform.

## What to do

- The valuation models (precompute, daily recalculation, board refresh, Monte Carlo included) and withdrawal's lifetime-snapshot longevity refresh run on the event loop. The yield after each projection (`await asyncio.sleep(0)`) still leaves stalls of up to about 0.18 s with default settings and about 0.86 s at 50,000 paths (milestone review M1). Run the pure model computation in a thread or process executor, so request handling is never blocked by it. Keep the database work and the unit of work on the loop. The domain stays pure (no I/O or executor in the domain).
- n10: a live request that inserts the same projection cache key waits on the dispatcher's uncommitted row. Shorten that window, for example by committing the cache write in its own short unit of work, or record a decision with the measured wait.
- Add a test that a request served during a long precompute is not delayed beyond a small bound. Use a deliberately slow fake model and measure the request latency.
- The P1 timing tests must still pass.

## Acceptance criteria

- No model computation runs on the event loop thread during the daily chain, the settings rerun or the lifetime-snapshot refresh. A test proves this.
- The architecture tests pass (application imports no `app.platform`; the domain stays pure).
- `make check` passes.
