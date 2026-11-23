---
id: "09"
title: Model accuracy check
depends_on: ["08", "D08"]
prd_refs: [F22, F18, F16, F36, P1, A3, A4, A10]
modules: [valuation]
---
# 09 — Model accuracy check

> Grilled on 2026-11-23; see Grill Decisions.

## Problem Statement

Spec 08 shows the owner four models side by side, each with low / fair / high targets and a score. But the owner can't tell which model to trust for a given ETF. A model whose high target is rarely reached would suggest limit sell prices that never fill. A model whose fair target is far off would mislead the plan. Without a record of past performance, the models give false confidence (Functionality PRD, Risks). Today the only defence is the owner's gut feeling.

## Solution

For each model and symbol, the app runs an accuracy check over the selected analysis period (F22). It goes back to past dates in the period and asks the same model, using only the data available up to that date, what it would have projected for a window of the same length as the selected sell window. Then it compares that projection with what the price actually did:

- **Hit rate:** the share of past dates where the model's high target was reached at any point within the window.
- **Median error:** the median of the relative error between the model's fair target and the actual close at the end of the window.

Both appear in the Accuracy column of the comparison table that spec 08 created (F18). They change when the owner changes the period or the window (F21). The check is vectorised, is cached the same way projections are, and is part of the projection timing test (P1).

## User Stories

1. As the owner, I want to see each model's hit rate for the current symbol, period and window, so that I know how often its high target was actually reached.
2. As the owner, I want to see each model's median error on its fair target, so that I know how far off its central estimate usually is.
3. As the owner, I want the accuracy figures in the same comparison table as the targets and scores, so that I can judge each model in one place.
4. As the owner, I want accuracy to be recalculated when I change the analysis period, so that it reflects the stretch of history I'm looking at.
5. As the owner, I want accuracy to be recalculated when I change the sell window, so that the hit rate is for the same window length as the targets I'm acting on.
6. As the owner, I want the recalculation to happen without a full page reload, so that comparing periods stays quick (F21).
7. As the owner, I want the Symbol screen to stay usable in under 1 second after a change, including accuracy, so that the check doesn't slow me down (F36).
8. As the owner, I want the check to use only the data available on each past date, so that the figures aren't flattered by hindsight.
9. As the owner, I want the check to use the model parameters currently in my settings, so that accuracy describes the model as I actually use it.
10. As the owner, I want to see how many past dates the figures are based on, so that I can discount figures built on very few samples.
11. As the owner, I want a clear "not enough history" state when the period is too short to test the window, so that I don't read meaning into empty figures.
12. As the owner, I want models that give no targets for the current window (technical indicators for windows over 3 months) to show "not applicable" instead of a misleading zero.
13. As the owner, I want Monte Carlo's accuracy measured on its 90th-percentile high and median fair, like the other models, so that all four models are compared the same way.
14. As the owner, I want the target source's row in the table to show accuracy too, so that I can see how the consensus or default model did.
15. As the owner, I want the accuracy figures to be repeatable for the same inputs, so that a reload doesn't show different numbers.
16. As the owner, I want a short explanation of what hit rate and median error mean on the Symbol screen, so that I read them correctly.
17. As the owner, I want the median error to show its sign (projection too high or too low), so that I know whether a model tends to be optimistic.
18. As the owner, I want accuracy shown for every symbol I've added, so that I can compare how well the models suit each ETF.
19. As the owner, I want accuracy cached for combinations I've already viewed, so that switching back is instant.
20. As the owner, I want the advice notice to stay visible alongside accuracy, so that a good hit rate isn't mistaken for a guarantee (F35).

## Implementation Decisions

- **Module:** all work lives in `valuation`. No new bounded context.
- **Domain:** a pure accuracy calculation in `valuation.domain`. Its inputs are a price series, a model with its parameters, the analysis period and the window length. It returns an accuracy result: hit rate, median fair error and sample count, or "not applicable" or "not enough history". No I/O, no clock, no randomness except a seeded generator for Monte Carlo (A3).
- **Backtest dates:** past evaluation dates are taken from the analysis period, wherever a full window of later prices exists. Each evaluation uses a trailing analysis period of the same length as the selected one, ending on that date. Sampling density (every trading day or a stride) is an open question below.
- **Hit:** the actual high (adjusted close) within the window from the evaluation date is at or above the model's high target. **Fair error:** (actual close at window end − fair target) ÷ fair target.
- **Monte Carlo cost:** running 10,000 paths per past date breaks the timing budget. The check uses a reduced, seeded path count for backtest dates (open question below). Live targets keep 10,000 paths.
- **Vectorisation:** the backtest runs on the single price-series load the projection already uses (one query per symbol and period, Performance coding rules). The per-date work is vectorised with numpy, with no per-date queries or loops calling the database.
- **Numbers:** accuracy figures are ratios, not money, but they cross the domain boundary as decimals under the rounding policy from 00a (A10).
- **Application:** the projection query use case from 08 is extended so that its result carries an accuracy result per model and for the target source. CQRS-lite: it is a query that reads the price series straight into result types (A4).
- **Cache:** accuracy is part of the cached projection result, keyed on (symbol, model, period, window, parameters, last price date), as in the stack PRD's hybrid cache. Precomputing accuracy for each symbol's suggested period in the daily job is spec 12.
- **Schema:** if the cache from 08 stores results as structured rows, an additive migration adds the accuracy fields in `valuation`'s schema. No cross-schema access (A8).
- **API:** the existing projection endpoint under `/api/v1` (from 08) returns accuracy per model and for the target source. The committed `openapi.json` and generated client are updated (A12). No new endpoint.
- **UI:** the Accuracy column in the comparison table (F18) shows hit rate, signed median error and sample count, with "n/a" and "not enough history" states and a short explanation. No calculation in the UI (A11).

## Testing Decisions

- A good test checks external behaviour through the accuracy calculation's public interface and the projection API, never internal steps. Expected values come from hand-worked examples, never from re-running the same formula.
- **Seam 1 (proposed — confirm in grill):** the pure accuracy function in `valuation.domain`. Unit tests on small, hand-built price series where the hit rate and median error can be worked out on paper. Examples: a steadily rising series where the trend model's high is always reached; a flat series; a series with one spike.
- **Seam 2 (proposed — confirm in grill):** the projection query endpoint (API test with a real database). It checks that accuracy is present per model, "n/a" for technical indicators on long windows, and "not enough history" on short periods.
- **Property-based (Hypothesis):** hit rate within 0…1. Sample count ≤ number of trading days in the period. No look-ahead: changing prices after the last evaluation date's window doesn't change the result. Deterministic for a fixed seed.
- **Performance:** the projection timing test (P1) is extended so that the live projection it times includes the accuracy check for all four models on the 30-year fake series, Max period and longest window, and still finishes in under 1 s.
- **N+1:** the API test runs under the N+1 detector. The backtest adds no queries.
- **E2E:** journey 2 (from 08) is extended to assert that the Accuracy column shows values after changing period and window.

## Acceptance Criteria

- [ ] For each model with targets for the current window, the comparison table shows hit rate, signed median fair error and sample count for the selected symbol, period and window.
- [ ] Technical indicators show "n/a" for windows over 3 months. Periods too short to test the window show "not enough history".
- [ ] The target-source row shows accuracy too.
- [ ] Changing the period or window updates accuracy without a full page reload.
- [ ] Results are identical for identical inputs (seeded Monte Carlo).
- [ ] The backtest uses only data up to each evaluation date (covered by a property test).
- [ ] Accuracy is cached with the projection result and keyed as in the stack PRD.
- [ ] The projection timing test includes accuracy and passes in under 1 s on the 30-year fake series.
- [ ] `openapi.json` and the generated client include the accuracy fields.
- [ ] The user manual explains hit rate and median error.

## Out of Scope

- Precomputing accuracy in the daily job for each symbol's suggested period: spec 12.
- Using accuracy to set model weights automatically: not in the PRDs. Weights stay a manual setting (F20, spec 08).
- Accuracy of the withdrawal plan or of the owner's sales against the baseline: spec 11 (F29).

## Open Questions for the Grill

1. **Sampling density of past dates.** Every trading day, or a stride (for example weekly)? *Recommendation:* every trading day for the deterministic models; a weekly stride for Monte Carlo, if needed to meet P1.
2. **Monte Carlo path count in the backtest.** *Recommendation:* 1,000 seeded paths per evaluation date, recorded in an ADR, with 10,000 kept for live targets.
3. **Trailing period for each evaluation date.** Should it be a period of the same length ending on the date, or everything from the period start up to the date? *Recommendation:* the same length, so that each evaluation mirrors how the model is used today. For Max, use all data up to the date.
4. **Minimum sample count before showing figures.** *Recommendation:* 20 evaluation dates. Below that, show "not enough history".
5. **Absolute or signed median error?** *Recommendation:* signed, shown as a percentage, so that bias is visible. Also show the median of absolute errors in a tooltip if it is cheap.

## Grill Decisions

Grilled on 2026-11-23. These override conflicting lines above. For each open question the draft's own recommendation was taken.

1. **Sampling density:** every trading day in the evaluation range, for every model. Monte Carlo moves to a weekly stride only if the P1 timing test fails without it; the implementer measures first and records the outcome as a decision.
2. **Monte Carlo in the backtest:** 1,000 seeded paths per evaluation date (10,000 stay for live targets), recorded in an ADR. Because accuracy uses only the end-of-window percentiles, each path is one exact GBM draw of the log price at the window end, N(μ·n, σ²·n) with n steps, rather than n daily steps (proposed — owner to confirm at plan review). One generator, seeded from (symbol, period, window, last price date, "backtest"), draws all dates at once.
3. **Trailing period:** each evaluation date uses a trailing period of the same length as the selected one, ending on that date; for Max, all data up to the date; for a custom period, the custom range's length (custom rule proposed — owner to confirm at plan review).
4. **Minimum sample count:** 20 evaluation dates. Below that the model shows "not enough history" with its sample count.
5. **Median error** is signed, shown as a percentage. The median of absolute errors is cheap (same arrays), so it is shown in a tooltip.
6. **Test seams.** Seam 1: the pure accuracy functions in `valuation.domain` on small hand-built series whose hit rate and median error are worked out on paper (rising, flat, one spike), plus the per-model historical-target functions checked against the live model functions on the same trailing data. Seam 2: the projection endpoint with a real database: accuracy present per model and for the target source, "n/a" for technical indicators on windows over 3 months, "not enough history" on short periods. Property tests: hit rate within 0…1, sample count ≤ trading days in the period, no look-ahead, determinism. The P1 timing test and the N+1 detector as stated.
7. **Evaluation dates and outcomes (proposed — owner to confirm at plan review).** Evaluation dates are the trading days *d* in the analysis period whose window end (d + window, calendar rules of 08 Grill Decision 11) is on or before the last price date, and whose trailing data meets the model's hard floor (08 Grill Decision 5); other dates are skipped, not counted. Hit: the highest close in (d, window end] ≥ the high target. Actual close at window end: the last close on or before the window end. Fair error = (actual − fair) ÷ fair.
8. **One load (proposed — owner to confirm at plan review).** The projection loads the series once, from the period start minus the period length (Max: everything) to the last price date, so every evaluation date has its trailing data; no other query is added.
9. **Target-source accuracy (proposed — owner to confirm at plan review).** For the consensus, per-date consensus targets are built from the per-model historical targets with the current weights and the same re-weighting rule, then scored like a model. For a default model: that model's accuracy, or the consensus's when the live result fell back.
10. **No migration (proposed — owner to confirm at plan review).** 08 stores cached results as a JSONB payload keyed with a result version (08 Grill Decision 16). 09 adds accuracy to the payload and bumps the version; no schema change.
11. **Rounding (proposed — owner to confirm at plan review).** Hit rate and errors cross the boundary as decimal ratios at 4 dp; the UI shows them as percentages with one decimal. Sample count is an integer.
12. **P1 fallback.** Serving accuracy from the cache only is not adopted. If P1 still fails after the weekly Monte Carlo stride, the task raises a hard stop for the owner.
13. **Slicing.** Scoring core first, then the historical targets per model in two parallel tasks, then the projection extension (API, cache, timing), then the Accuracy column. See plan 09.

## Further Notes

- The hit definition matches how the owner uses the high target: as a limit sell price that fills if the price touches it at any time in the window.
- If P1 can't be met even with the reductions above, the fix-forward option is to serve accuracy from the cache only, with live computation in the background. That would need a grill decision, because F21 expects a synchronous recalculation.
