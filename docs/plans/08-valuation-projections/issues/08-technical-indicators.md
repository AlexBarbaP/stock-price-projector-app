# 08: Technical indicators model

**Spec:** docs/specs/08-valuation-projections.md (Grill Decisions override the body)
**Plan:** docs/plans/08-valuation-projections/plan.md ("Shared contract for the model tickets" is binding)

**What to build:** `models/technical.py` replaces the stub, by Grill Decision 4. Targets only when `horizon.short`: lower / middle / upper Bollinger band (length, width × population std) on the last day; otherwise no targets with the reason "No targets for windows over 3 months". Score = mean of three capped sub-scores: 200-day distance (±20 % → ±100), (%B − 0.5) × 200, (RSI − 50) × 2.5 with Wilder's RSI. The three indicator functions are public domain helpers, tested at Seam 1.

**Blocked by:** 04

**Status:** open

- [ ] Flat series of 200 closes at 100, window 1 month: low = fair = high = 100.0000, score 0 (%B 0.5, RSI 50, distance 0)
- [ ] Bollinger: last 20 closes alternating 99, 101, ending on 101: bands 98 / 100 / 102, %B 0.75 → sub-score 50
- [ ] RSI(14): 15 closes with 10 rises of +1 and 4 falls of −1: RSI 71.4286 → sub-score 53.5714
- [ ] 200-day distance: 199 closes at 100, then 120: average 100.1, distance 0.198801 → sub-score 99.4006; a +25 % distance caps at 100
- [ ] Window 4 months: no targets with the reason; the score is still given
- [ ] 150 closes: Bollinger targets with a `TOO_FEW_DATA` warning, and no score (below the 200-day hard floor, reason given)
- [ ] Hypothesis: low ≤ fair ≤ high, score within range, deterministic
