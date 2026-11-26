# 0047. Projection cache key and payload

- **Status:** accepted
- **Date:** 2026-11-26

## Context

Projecting a symbol runs up to four models over its price history, and Monte Carlo is the costly one. The result changes only when the price data or a model's own inputs change. Settings changes (`ValuationSettingsChanged`, ADR 0046) must not need a cross-module handler or a purge job. See spec 08 and ticket 10.

## Decision

Each model's `ModelResult` is cached on its own in `valuation.projection_cache` (JSONB payload, migration 0003). The key is: symbol, model, period string, window string, last price date, `RESULT_VERSION`, and a parameters hash. The hash is SHA-256 over canonical JSON of that model's parameters plus its `min_points`. Monte Carlo seed inputs are all key fields, so a seeded run reproduces.

The cache is content-addressed: a settings change that touches a model's parameters or minimum points produces a different key and so a miss. We do not invalidate on `ValuationSettingsChanged`. Weights, thresholds, target source, period rule and data age are applied per request and are never cached or hashed.

There is no eviction by age or size at first (see the 2026-11-26 spec 12 update: later, the precompute prunes). A `RESULT_VERSION` bump (made when a model's maths or the payload shape changes) orphans old rows; they stay unread.

## Consequences

- Changing weights, thresholds or target source takes effect at once with no recompute.
- No event handler, purge job or cross-module coupling for invalidation.
- Known gap: if past closes are rewritten while the last price date stays the same, a stale result is served. Grill Decision 1 accepted this; the fix is to bump `RESULT_VERSION` or truncate the table.
- Changing the `AnalysisPeriod` or `SellWindow` string forms only causes misses.
- Orphaned rows accumulate until the table is truncated; acceptable for one user.

## Update 2026-11-26: accuracy in the cached result (spec 09 ticket 04)

- `ModelResult` (`domain/model_result.py`) carries an optional `accuracy` (an `AccuracyResult`; `None` when the projection was made without the accuracy check). Each model's accuracy is part of its cached payload, so a cache hit returns it with no backtest.
- `RESULT_VERSION` (`domain/projection_cache.py`) is now 3: results with accuracy. `RESULT_VERSION_WITHOUT_ACCURACY = -RESULT_VERSION` is the version of results made without it (`ProjectSymbol` with `include_accuracy=False`). Tying the two means one bump moves both, and they can never collide. The old version-2 rows are orphaned like any other old version.
- The target source's accuracy is computed per request and never cached, for the same reason as weights and target source (they are not in the key). When the Default model gives its own targets, its cached accuracy is read and no backtest runs. When the Consensus is the source, the historical targets of every weighted model run for each request: the backtests are recomputed even when all four models hit the cache. With task 09-06 they cost tens of milliseconds on any analysis period of a 30-year series (record high about 9 to 57 ms, worst case about 100 ms on a long decline). P1 cases (Max, 10Y, long custom periods; 10,000 and 50,000 paths) all finish under 1 s, about 0.78 to 0.82 s at 50,000 paths, almost all of it the live Monte Carlo (`backend/tests/valuation/test_projection_timing.py`).
- Backtests of fresh (cache-missed) models run in the same pass, on one evaluation plan; each model's accuracy then drops dates below its own hard floor.

## Update 2026-11-26 (spec 12 ticket 03): precompute and pruning

- The latest trading day precomputes every sell window preset (`SellWindow.PRESETS`) at the suggested period for every Symbol (`PrecomputeProjections`), so the first screen load after the daily run is a cache hit. The keys equal the live keys (same `project_loaded` path, same `RESULT_VERSION`, same window and period strings).
- The precompute is write-only: it never reads the cache, builds results through a buffer cache and writes them with one batched `put_many` (an existing entry is kept: `ON CONFLICT DO NOTHING`). Per-projection reads and writes would repeat one query shape past the N+1 threshold. Cost: a rerun recomputes models whose parameters did not change.
- For each Symbol whose precompute succeeded, one `prune_older` statement deletes that Symbol's entries with an older last price date. So "no eviction" no longer holds: entries of the latest price date stay, older ones go (custom period or window entries included). Entries for the same or a newer date are never deleted. A `RESULT_VERSION` bump still orphans rows of the latest date until the next price date prunes them.
- Model work yields to the event loop (`await sleep(0)`) after each projection so requests are not starved. Running the models in an executor is a recorded leftover (the models share the async session, so it is not simple).
