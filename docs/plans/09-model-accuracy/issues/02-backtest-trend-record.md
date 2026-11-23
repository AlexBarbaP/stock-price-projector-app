# 02: Historical targets for the trend channel and record high models

**Spec:** docs/specs/09-model-accuracy.md (Grill Decisions override the body)
**Plan:** docs/plans/09-model-accuracy/plan.md ("Shared contract for tickets 01–04" is binding)

**What to build:** `historical_targets_trend_channel` (rolling least squares via cumulative sums of t, y, t², t·y and y², residual σ from the same sums) and `historical_targets_record_high` (trailing CAGR, trailing record high, trailing median daily drawdown; Max uses the expanding window with an incremental median; fixed-length periods may use `sliding_window_view`), each producing low, fair, high and score per evaluation date as 08's live `run` would on `closes[trailing_start : index + 1]`.

**Blocked by:** 01

**Status:** open

- [ ] Equality with the live model: on a seeded random-walk series of 600 closes, for 3Y, 1Y and Max periods and 1-week, 3-month and 1-year windows, every evaluation date's low / fair / high / score equals 08's `run` on the trailing slice to 1e-9 (checked on all dates for short series, a sample of 50 dates otherwise)
- [ ] Hand-worked: on ticket 08-02's pure exponential series (closes 100·e^(0.0002·d)), every evaluation date's fair equals the series extended to its window end and σ = 0; on 08-07's five-close series the last evaluation date matches its worked values
- [ ] No look-ahead (Hypothesis): changing close j changes targets only for evaluation dates with index ≥ j
- [ ] 7,800 closes, Max period, 5-year window: both functions together well inside the P1 budget (loose check; 04's timing test is binding)
