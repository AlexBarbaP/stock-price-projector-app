# 02: Log-linear trend channel model

**Spec:** docs/specs/08-valuation-projections.md (Grill Decisions override the body)
**Plan:** docs/plans/08-valuation-projections/plan.md ("Shared contract for the model tickets" is binding)

**What to build:** `app/valuation/domain/models/trend_channel.py`: fit log(close) against calendar days since the period start by least squares; σ = population std of the residuals; fair = exp(trend at the horizon's end date); low / high = fair × e^(∓kσ); z = residual of the last close ÷ σ (0 when σ = 0); score = clamp(z × 50, ±100). Warnings and hard floor per the shared contract.

**Blocked by:** 01

**Status:** open

- [ ] Pure exponential: closes 100·e^(0.0002·d) on every calendar day d = 0…999 from 2024-01-01, window 10 weeks: low = fair = high = 123.8375 (4 dp), score 0 (last close 122.1159)
- [ ] Residual example: closes 110.5171, 90.4837, 90.4837, 110.5171 (100·e^(±0.1)) on 2026-01-05…2026-01-08, window 1 week, k = 1: fair 100.0000, low 90.4837, high 110.5171, score 50; with k = 2: low 81.8731, high 122.1403
- [ ] 100 closes with min points 250: targets plus a `TOO_FEW_DATA` warning (have 100, need 250); 2 closes: no value with the reason
- [ ] Hypothesis: for any positive series of ≥ 3 closes and any window, low ≤ fair ≤ high and score within −100…+100; same input → same output
- [ ] Vectorised numpy, no Python loop over closes; no I/O, clock or randomness
