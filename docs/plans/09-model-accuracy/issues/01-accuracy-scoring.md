# 01: Evaluation dates, hit rate, median error and accuracy result

**Spec:** docs/specs/09-model-accuracy.md (Grill Decisions override the body)
**Plan:** docs/plans/09-model-accuracy/plan.md ("Shared contract for tickets 01–04" is binding)

**What to build:** In `app.valuation.domain.accuracy`: `EvaluationPlan` and `evaluation_plan(...)`, `HistoricalTargets`, `AccuracyResult` (`Measured`, `NotEnoughHistory`, `NotApplicable`) and `score_accuracy(...)`, vectorised with numpy, by Grill Decisions 3, 4, 5 and 7.

**Blocked by:** None - can start immediately (spec 08 must be done; it is a spec dependency)

**Status:** open

- [ ] `evaluation_plan` on 10 weekday closes Mon 2026-01-05 … Fri 2026-01-16, Max period, window 1 week, hard floor 1: indices [0, 1, 2, 3, 4], window-end indices [5, 6, 7, 8, 9], trailing starts all 0
- [ ] Same series, a fixed-length period of 3 calendar days: trailing start of 2026-01-09 is the index of 2026-01-07; dates whose trailing slice is below the hard floor are skipped
- [ ] `score_accuracy`, daily closes 100, 101, …, 109 on 2026-01-01 … 2026-01-10, window 1 week (3 evaluation dates), high [106, 109, 108], fair = close × 1.10, `min_samples=1`: hit rate 0.6667, median error −0.0279 (errors −0.027273, −0.027903, −0.028520), median absolute error 0.0279, samples 3
- [ ] Same input with the default `min_samples=20`: `NotEnoughHistory(samples=3)`
- [ ] Flat 100 with one spike to 120 on 2026-01-06, high 110 everywhere, fair 100: hit rate 1.0, median error 0; the same series without the spike: hit rate 0.0, median error 0
- [ ] A NaN target on a date drops that date from the sample count
- [ ] Hypothesis: hit rate within 0…1; samples ≤ number of closes in the period; `median_abs_error` ≥ |`median_error`|
- [ ] No Python loop over evaluation dates in `score_accuracy` (vectorised max over each window via a running structure or `sliding_window_view`)
- [ ] Glossary: Hit rate, Median error, Evaluation date added before use
