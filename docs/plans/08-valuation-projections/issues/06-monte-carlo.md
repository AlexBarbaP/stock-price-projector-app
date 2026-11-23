# 06: Monte Carlo (GBM) model, GBM simulation primitive and published simulate_gbm

**Spec:** docs/specs/08-valuation-projections.md (Grill Decisions override the body)
**Plan:** docs/plans/08-valuation-projections/plan.md ("Shared contract for the model tickets" and "Contracts with other specs" are binding)

**What to build:** In `app.valuation.domain`: a GBM primitive `simulate_gbm_paths(start, drift, volatility, steps, paths, rng, withdrawals=None)` (vectorised log-normal steps; withdrawals subtracted after each step, floored at 0) and the estimator of daily drift and volatility from log returns (mean, population std). `models/monte_carlo.py` replaces the stub: `horizon.steps` steps, `params.paths` paths, low / fair / high = 10th / 50th / 90th percentile of the terminal price, `touch_probability` = share of paths whose maximum reaches the high, no score. In the application layer, `simulate_gbm(GbmSimulationRequest) -> GbmSimulationResult` on `ValuationApi`, exactly as in the plan's "Contracts with other specs" (the seed becomes `default_rng` in the application layer).

**Blocked by:** 04

**Status:** open

- [ ] Zero volatility: closes 100·e^(0.001·(i − 119)) for i = 0…119 on the 120 weekdays ending Friday 2026-11-20, window 2 weeks (10 steps): low = fair = high = 101.0050, touch probability 1.0000
- [ ] Same seed → identical result; a different seed → a different result on a volatile series (Hypothesis determinism property)
- [ ] Hypothesis: low ≤ fair ≤ high; touch probability within 0…1; no score
- [ ] `simulate_gbm` with a constant `daily_values` series (drift 0, volatility 0), start 100,000, monthly withdrawal 10,000, horizon 12 months, 100 paths: `drift_annual` 0, `volatility_annual` 0, every path `months_paid` 10; with withdrawal 9,000: every path 11 (month 12 has 1,000 left before withdrawal); with withdrawal 0: every path 12
- [ ] `daily_values` 100·e^(0.001·i), i = 0…99: `drift_annual` = 0.252000, `volatility_annual` = 0.000000 (6 dp); same estimates as the Monte Carlo model on that series
- [ ] `months_paid` has one entry per path; same seed → identical tuple; invalid input (fewer than 3 values, a non-positive value, paths 0) rejected
- [ ] 10,000 paths × 1,260 steps (5-year window) runs comfortably inside the P1 budget (loose check here; ticket 14 is binding)
- [ ] ADR "Monte Carlo generator and seeding" (PCG64 via `default_rng`, seed derivation, exact numpy pin, published `simulate_gbm` for spec 11) added to the index
