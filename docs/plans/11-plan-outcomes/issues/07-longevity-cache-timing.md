# 11-07 Longevity cache and timing (cleanup)

Built from spec 11 leftovers (`python3 scripts/backlog_report.py leftovers 11`, items n4, n10, n11, n15, n19, n20, n21). Backend only.

## What to do

- n15: the P1 longevity timing test reads prices from an in-memory fake. Time it through the real Postgres price store (testcontainers, worst case: 25 held ETFs, Max history, the 50-year horizon, 10,000 paths, a what-if target). Build the longevity cache key from a cheap latest-price-date read, so a warm cache skips the full history read (`project_longevity.py:73-81`). The 1 s budget must hold with a margin, and the test must fail if it does not.
- n10, n20: move the longevity cache from a module-level object to an instance owned by the app (for example `app.state` or the composition root), so app instances and tests do not share it.
- n21 and n10: the cache key ignores older-history changes such as a backfill. Include something cheap that changes on a backfill (for example the history row count or a marketdata history version, if the published interface has one), or record a decision with the reason it is accepted.
- n10: the snapshot handler guards from the leftover text (see n10 in the leftovers output).
- n19: the lifetime-snapshot query returns a result type, not the domain aggregate (CQRS rule: queries read projections into result types).
- n4: `longevity_seed` docstring; `ProjectedLifetime` and `LongevityResult` enforce months <= horizon and `beyond_horizon` iff months == horizon, in their constructors.
- n11: note only. The combined timing at the 50,000-path settings maximum (live projection about 0.83 s plus longevity about 0.3 s) matters only if both are ever on one page. Record a decision; no code.

## Acceptance criteria

- Each item is done with a test, or recorded as a decision with its reason.
- The N+1 detector stays green; no threshold raised.
- `make check` passes.
