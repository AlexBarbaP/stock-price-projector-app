# 03: Historical targets for the Monte Carlo and technical indicators models

**Spec:** docs/specs/09-model-accuracy.md (Grill Decisions override the body)
**Plan:** docs/plans/09-model-accuracy/plan.md ("Shared contract for tickets 01–04" is binding)

**What to build:** `historical_targets_monte_carlo`: trailing daily drift and volatility per evaluation date from cumulative sums of log returns; 1,000 terminal draws per date of log price N(μ·n, σ²·n) with n = that date's weekday steps (Grill Decision 2), from one generator seeded with the backtest salt; low / fair / high = 10th / 50th / 90th percentile. Weekly stride only if ticket 04's timing test needs it (measure first, record the decision). `historical_targets_technical`: `NotApplicable("No targets for windows over 3 months")` when the window is not short; otherwise rolling Bollinger bands on each evaluation date (and the score for the target-source consensus).

**Blocked by:** 01

**Status:** open

- [ ] Monte Carlo, zero volatility (closes 100·e^(0.001·i) on weekdays): every date's low = fair = high = close × e^(0.001·n)
- [ ] Monte Carlo distribution check: on a seeded GBM series, per-date fair is within 3 standard errors of the analytic median close × e^(μ·n), and the 10th/90th percentiles of the analytic log-normal likewise
- [ ] Same inputs → identical arrays; different last price date → different draws
- [ ] Technical: equality with 08's `run` (Bollinger targets and score) on all evaluation dates of a 600-close seeded series, 1-month window, to 1e-9; a 4-month window returns `NotApplicable` with the reason
- [ ] No look-ahead (Hypothesis) for both functions
- [ ] ADR "Monte Carlo backtest sampling" (1,000 terminal draws per date, exact for GBM terminal percentiles, backtest seed salt, stride fallback) added to the index
