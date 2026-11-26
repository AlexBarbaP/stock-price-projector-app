# 0047. Projection cache key and payload

- **Status:** accepted
- **Date:** 2026-11-26

## Context

Projecting a symbol runs up to four models over its price history, and Monte Carlo is the costly one. The result changes only when the price data or a model's own inputs change. Settings changes (`ValuationSettingsChanged`, ADR 0046) must not need a cross-module handler or a purge job. See spec 08 and ticket 10.

## Decision

Each model's `ModelResult` is cached on its own in `valuation.projection_cache` (JSONB payload, migration 0003). The key is: symbol, model, period string, window string, last price date, `RESULT_VERSION`, and a parameters hash. The hash is SHA-256 over canonical JSON of that model's parameters plus its `min_points`. Monte Carlo seed inputs are all key fields, so a seeded run reproduces.

The cache is content-addressed: a settings change that touches a model's parameters or minimum points produces a different key and so a miss. We do not invalidate on `ValuationSettingsChanged`. Weights, thresholds, target source, period rule and data age are applied per request and are never cached or hashed.

There is no eviction. A `RESULT_VERSION` bump (made when a model's maths or the payload shape changes) orphans old rows; they stay unread.

## Consequences

- Changing weights, thresholds or target source takes effect at once with no recompute.
- No event handler, purge job or cross-module coupling for invalidation.
- Known gap: if past closes are rewritten while the last price date stays the same, a stale result is served. Grill Decision 1 accepted this; the fix is to bump `RESULT_VERSION` or truncate the table.
- Changing the `AnalysisPeriod` or `SellWindow` string forms only causes misses.
- Orphaned rows accumulate until the table is truncated; acceptable for one user.
