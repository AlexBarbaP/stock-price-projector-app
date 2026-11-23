# 03: Pure longevity functions

**Spec:** docs/specs/11-plan-outcomes.md (Grill Decisions override the body)
**Plan:** docs/plans/11-plan-outcomes/plan.md ("Contracts with other specs" is binding)

**What to build:** Pure functions in `withdrawal.domain` around the simulation (Grill Decisions 5–8): the combined holdings-weighted daily value series over the common history, the seed from (holdings fingerprint, target, paths, horizon, last price date), and the result from per-path months paid: median and pessimistic (10th percentile, nearest rank) years lasted, 1 decimal, or beyond the horizon ("50+ years").

**Blocked by:** —

**Status:** open

- [ ] `combined_value_series(holdings, series_by_symbol)`: from the latest first close among held symbols; Grill Decision 13's d1–d3 example
- [ ] `longevity_seed(...)`: first 8 bytes of SHA-256, stable across runs
- [ ] `LongevityResult.from_months_paid(months_paid, horizon_months)`: Grill Decision 8's 10-path example; 120 → 10.0, 100 → 8.3; all beyond → `beyond_horizon`; empty holdings → 0 years
- [ ] Hypothesis: pessimistic ≤ median; results deterministic; more months paid never lowers the result
- [ ] Glossary (doc-writer): Longevity projection, Projected lifetime, Pessimistic case
