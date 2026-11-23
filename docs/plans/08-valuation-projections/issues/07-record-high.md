# 07: Record high / drawdown model

**Spec:** docs/specs/08-valuation-projections.md (Grill Decisions override the body)
**Plan:** docs/plans/08-valuation-projections/plan.md ("Shared contract for the model tickets" is binding)

**What to build:** `models/record_high.py` replaces the stub, by Grill Decisions 3 and 12: g = CAGR first → last close (years = days ÷ 365.25); fair = last close × (1 + g)^t; high = the period's record high × (1 + g)^t; low = fair × (1 − median daily drawdown); score = 100 − 200 × F.

**Blocked by:** 04

**Status:** open

- [ ] Closes 100, 200, 150, 120, 146.41 on 2020-01-01, 2021-01-01, 2022-01-01, 2023-01-01, 2024-01-01; window 4 years (t = 4.0): g = 0.1, fair 214.3589, high 292.8200, low 160.7692 (median drawdown 0.25), score −50 (today's drawdown 0.26795, F = 3 ÷ 4)
- [ ] A series never below its running maximum: low = fair, score +100
- [ ] A series whose last close is its deepest drawdown: score −100
- [ ] 100 closes with min points 250: targets plus a `TOO_FEW_DATA` warning; 1 close: no value with the reason
- [ ] Hypothesis: low ≤ fair ≤ high, score within range, deterministic
- [ ] Vectorised (running maximum via `numpy.maximum.accumulate`)
