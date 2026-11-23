# 04: Longevity projection end to end

**Spec:** docs/specs/11-plan-outcomes.md (Grill Decisions override the body)
**Plan:** docs/plans/11-plan-outcomes/plan.md ("Contracts with other specs" is binding)

**What to build:** `ProjectLongevity(target | None)` reads holdings and the Max-period closes (batch), builds the combined series, calls `ValuationApi.simulate_gbm` (10,000 paths, 600 months, monthly withdrawal target ÷ 12, derived seed), caches the result in process and returns `LongevityResult`. A `LifetimeSnapshot` aggregate per year is refreshed by withdrawal's handler on `PlanRecalculated` at the saved target.

**Blocked by:** 03

**Status:** open

- [ ] Additive migration: `lifetime_snapshot` (PK year, median and pessimistic months, beyond flag, target, computed_at)
- [ ] In-process LRU keyed on (holdings fingerprint, target, paths, horizon, last price date)
- [ ] `GET /api/v1/withdrawal/longevity?target=` (what-if target validated ≥ 0, never stored) and `GET /api/v1/withdrawal/lifetime-snapshots` (cursor-paginated)
- [ ] Tests at seam 2: `ProjectLongevity` with fake portfolio and market-data interfaces and the real `ValuationApi.simulate_gbm` on a flat series: €100k/€10k → 10.0 years, €12k → 8.3, €1k and €0 → 50+, no holdings → 0; holdings or target change → new result; same inputs → same result
- [ ] Handler test: `PlanRecalculated` delivered → one snapshot for the year; delivered twice → same row
- [ ] API tests against a real database: problem details on invalid target, session required
- [ ] P1 timing test extended to include the longevity projection on the 30-year fake series; still under 1 s
- [ ] If `ValuationApi.simulate_gbm` does not exist as in the Contracts, raise an `agent` hard stop instead of writing a second GBM
- [ ] `make codegen` diff committed
