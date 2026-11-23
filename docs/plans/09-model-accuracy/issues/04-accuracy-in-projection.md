# 04: Accuracy per model and target source in ProjectSymbol, API, cache and timing test

**Spec:** docs/specs/09-model-accuracy.md (Grill Decisions override the body)
**Plan:** docs/plans/09-model-accuracy/plan.md ("Shared contract" and "Contracts with other specs" are binding)

**What to build:** `ProjectSymbol` loads the series once from the period start minus the period length (Max: all) to the last price date (Grill Decision 8), runs `evaluation_plan`, the four historical-target functions and `score_accuracy`, and builds the target source's accuracy (`consensus_historical_targets` with the current weights; a default model uses its own, or the consensus's when the live result fell back). `include_accuracy: bool = True` parameter; 08's `window_valuations` passes `False`. Accuracy goes into the cached per-model payload; the cache result version is bumped (accuracy-less entries keep their own version). The projection response gains the `accuracy` object per model and for the target source; `make codegen`. The P1 timing test (08 ticket 14 helper) now includes accuracy for all four models.

**Blocked by:** 02, 03

**Status:** open

- [ ] Seam 2 (`ProjectSymbol` with fakes): accuracy present per model; technical `not_applicable` for a 1-year window; `not_enough_history` with its sample count on a 6M period with a 5-year window; target-source accuracy present for consensus and for a default model, including the fallback case
- [ ] `consensus_historical_targets` on two models with hand-picked per-date arrays (one NaN date) matches 08's consensus rule: equal weights, highs [100, 110] and [120, NaN] → [110, 110]
- [ ] Identical inputs → identical accuracy (seeded Monte Carlo); `include_accuracy=False` returns none and is cached separately
- [ ] API test with a real database under the N+1 detector: still one price query; accuracy fields present with Decimal 4 dp ratios
- [ ] The P1 timing test (30-year fake series, Max period, 5-year window, all four models, accuracy) passes under 1 s; if Monte Carlo needs the weekly stride, the decision is recorded; if still over budget, raise a hard stop (Grill Decision 12)
- [ ] `openapi.json` and the generated client updated
