# Plan: 09 Model accuracy check

**Spec:** [docs/specs/09-model-accuracy.md](../../specs/09-model-accuracy.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

Builds on plan 08's shared contract (value objects, model functions, consensus, `ProjectSymbol`, projection cache). The scoring core lands first, then the historical targets per model in two parallel tasks, then the projection extension (API, cache version, timing), then the Accuracy column.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Accuracy per model and for the target source in the projection, within the P1 budget, shown in the comparison table | 1450 |
| cleanup | Run-time tasks added during the build | 0 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | accuracy-scoring | Evaluation dates, hit rate, median error and accuracy result | — | complex | | | 250 | M1 |
| 02 | backtest-trend-record | Historical targets for the trend channel and record high models | 01 | complex | | | 350 | M1 |
| 03 | backtest-mc-technical | Historical targets for the Monte Carlo and technical indicators models | 01 | complex | | | 300 | M1 |
| 04 | accuracy-in-projection | Accuracy per model and target source in `ProjectSymbol`, API, cache and timing test | 02, 03 | complex | | | 300 | M1 |
| 05 | accuracy-column | Accuracy column in the comparison table and journey 2 extension | 04 | standard | ✓ | | 250 | M1 |
| 06 | p1-all-periods | P1 holds for every analysis period | — | complex |  |  | 200 | M1 |
| 07 | accuracy-tidy | Accuracy tidy | — | standard | ✓ |  | 120 | cleanup |

Table rules (machine-read): `ID` two digits, not `00` (docs task) or `99` (closing task); a blocker is in the same or an earlier milestone; `Slug` matches `[a-z0-9][a-z0-9-]*` (the task stack name is `<spec-id>-<ID>-<Slug>`); `Blocked by` is `—` or comma-separated IDs; `Complexity` is `standard` or `complex`; `UI` and `Schema` are `✓` or empty; `Lines` is the estimated changed lines without tests, generated code and docs; `Milestone` names a row of the Milestones table. Tickets are `issues/<ID>-<Slug>.md`.

No schema task: accuracy rides in 08's JSONB cache payload with a bumped result version (Grill Decision 10).

## Shared contract for tickets 01–04

All in `app.valuation.domain.accuracy` (pure; numpy; no I/O, clock or `default_rng`), using plan 08's types.

| Name | Shape |
| --- | --- |
| `EvaluationPlan` | Built by `evaluation_plan(series, period, window, hard_floor)`: `indices` (int array of evaluation dates in `series`), `window_end_index` (int array: index of the last close on or before each window end), `trailing_start_index` (int array: first index of each date's trailing period; Max → 0). Dates per Grill Decisions 3 and 7. |
| `HistoricalTargets` | `high: ndarray`, `fair: ndarray` (float, one per evaluation date, NaN where the model gives no value), `low: ndarray`, `score: ndarray \| None`. |
| `historical_targets_<model>(series, plan, horizon_template, params, rng) -> HistoricalTargets \| NotApplicable` | One per model (`trend_channel`, `record_high` in 02; `monte_carlo`, `technical` in 03), vectorised over evaluation dates, each date using only `closes[trailing_start : index + 1]`. Must equal the live model function run on the same trailing slice (to 1e-9; Monte Carlo: same distribution, not same draws). |
| `score_accuracy(series, plan, targets, min_samples=20) -> AccuracyResult` | Hit: max close in `(index, window_end_index]` ≥ high. Error: (close[window_end_index] − fair) ÷ fair. Dates with NaN targets are dropped from the sample. |
| `AccuracyResult` | One of `Measured(hit_rate, median_error, median_abs_error, samples)`, `NotEnoughHistory(samples)`, `NotApplicable(reason)`; floats in the domain, Decimal 4 dp at the boundary. |
| `consensus_historical_targets(per_model, weights) -> HistoricalTargets` | Per-date weighted mean with re-weighting, the same rule as 08's `consensus`, vectorised (ticket 04). |

Backtest seed: `derive_seed(symbol, period, window, last_date, salt="backtest")` (plan 08, ticket 01); one generator for the whole Monte Carlo backtest.

## Contracts with other specs

### Consumed (spec 08)

| What | Where in plan 08 |
| --- | --- |
| `PriceSeries`, `AnalysisPeriod` (with `length_days`), `SellWindow`, `Horizon`, `ModelId`, model params, hard floors, `derive_seed` with `salt` | Shared contract, ticket 01 |
| Model functions `run(...)` per model (the reference the historical targets must match) | Tickets 02, 06, 07, 08 |
| `consensus` re-weighting rule, `TargetSource`, `DefaultModel` fallback | Ticket 03 |
| `ProjectSymbol`, `Projection`, `ModelProjection`, `TargetSourceProjection`, projection endpoint, `PriceSeriesSource` | Ticket 04 |
| `ProjectionCache` with JSONB payload and result version constant | Ticket 10 |
| P1 timing test helper | Ticket 14 |
| Comparison table and its rows on the Symbol screen | Ticket 05 |

### Published

- No new application-interface method, event, Settings field or Dashboard tile.
- The projection endpoint `GET /api/v1/valuation/symbols/{symbol_id}/projection` gains `accuracy` on each `ModelProjection` and on `TargetSourceProjection`: `{status: "measured" | "not_enough_history" | "not_applicable", hit_rate, median_error, median_abs_error: Decimal | null, samples: int | null, reason: str | null}`.
- Spec 12 precomputes projections for its presets through `ProjectSymbol`, so its cache entries include accuracy automatically. `window_valuations` (08) does not compute accuracy: it calls `ProjectSymbol` with `include_accuracy=False` (added by ticket 04; default `True`) so 10's plan stays fast; cache entries made without accuracy use a separate result version (proposed — owner to confirm at plan review).
- The P1 timing test now includes accuracy for all four models; spec 11 extends it further.

## Acceptance coverage

| Spec acceptance criterion | Tickets |
| --- | --- |
| Table shows hit rate, signed median error and sample count per model with targets | 01, 02, 03, 04, 05 |
| Technical "n/a" over 3 months; "not enough history" on short periods | 01, 03, 04, 05 |
| Target-source row shows accuracy | 04, 05 |
| Period or window change updates accuracy without reload | 05 |
| Identical inputs give identical results (seeded Monte Carlo) | 03, 04 |
| Only data up to each evaluation date (property test) | 01, 02, 03 |
| Accuracy cached with the projection, keyed as in the stack PRD | 04 |
| Timing test includes accuracy and passes under 1 s | 04 |
| `openapi.json` and generated client include accuracy fields | 04 |
| Manual explains hit rate and median error | 05 |

## Decisions recorded at planning

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-23 | plan | How do the historical targets stay faithful to the live models? | Reimplement per date with loops; vectorised twins checked against the live functions | Vectorised twins, each tested against the live `run` on sampled trailing slices | Loops over ~7,500 dates break P1; the equality test keeps one meaning per model. |
| 2026-11-23 | plan | Does 10's batch read pay for accuracy? | Always; opt-out flag | `include_accuracy=False` for `window_valuations` | 10 and 12's label refresh need no accuracy; keeps their batch calls fast. |

## Decision log

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-26 | 01 | How long is a preset period's trailing period on an evaluation date? | Calendar days of the resolved period (length_days); the preset resolved to end on the evaluation date | The preset resolved to end on the evaluation date (Max: all data up to it); custom periods use their length in calendar days | Mirrors exactly how the live projection resolves the preset on the last price date, so ticket 02/03's twins compare against the same slice; calendar-day lengths of month presets drift by leap days. |
| 2026-11-26 | 01 | What happens to an evaluation date with no close after it inside its window (data gap)? | Skip it; score it with an empty window | Skip it in evaluation_plan (window_end_index must be after the date) | An empty window has no highest close and no actual outcome; Grill Decision 7 asks for a full window of later prices. |
| 2026-11-26 | 01 | How is the max close over each variable-length window computed without a per-date loop? | sliding_window_view (fixed length only); sparse table range-max | Sparse table range-max (loop over ~13 power-of-two levels, not dates) | Windows vary in trading-day length; the sparse table is O(n log n) and scores 30 years in about 3 ms. |
| 2026-11-26 | 01 | Which NaN targets drop an evaluation date from the sample? | NaN high or fair; any NaN target including low | NaN high or fair | Only high (hit) and fair (error) are scored; low plays no part in accuracy. |
| 2026-11-26 | 03 | Where do the Monte Carlo and technical historical-target functions live, given 09-02 adds its two models in parallel? | Append to app.valuation.domain.accuracy; one new module per model | New modules app.valuation.domain.accuracy_monte_carlo and accuracy_technical, importing EvaluationPlan/HistoricalTargets/NotApplicable from accuracy | Avoids a merge conflict with 09-02 in accuracy.py; accuracy keeps the shared contract types, each model's twin sits beside it. |
| 2026-11-26 | 03 | What is the horizon_template argument of historical_targets_<model>? | A Horizon; the SellWindow | The SellWindow: each date's horizon (end date, weekday steps, short) is derived from it and the evaluation date | A Horizon is tied to one last date and close; the window is the only per-call constant, and Horizon.of(window, date, close) is how the live use case builds it. |
| 2026-11-26 | 03 | Does the Monte Carlo backtest need the weekly stride (Grill Decision 1)? | Every evaluation date; weekly stride | Every evaluation date, no stride | Measured on the 30-year fake series, Max period: 6,522 dates with the 5Y window take about 107 ms, 7,803 dates with 1M about 128 ms (best of 5). Ticket 04's timing test makes the final call; the stride stays the fallback. |
| 2026-11-26 | 03 | How are the backtest's 10th/50th/90th percentiles taken from 1,000 terminal draws cheaply? | np.percentile over a dates x 1,000 price matrix; partition the standard normals and interpolate between the two order statistics in price space | np.partition on the normals, exp of the two neighbouring order statistics, then numpy's linear interpolation | The terminal price is monotone in Z (sigma >= 0), so this equals np.percentile on the terminal prices, without sorting or exponentiating every draw. |
| 2026-11-26 | 03 | How is Wilder's RSI, which restarts at each trailing slice's first close, vectorised over dates with different slice starts? | Per-date Python loop; one global Wilder-smoothed sequence F with avg = a^m (seed - F[s+L]) + F[i] | Global sequence plus the closed-form correction (one O(n) pass over the series) | The smoothing is linear, so the restart is exact up to rounding (equal to the live rsi to 1e-9 in the tests); a^m stays in (0, 1], so nothing overflows. |
| 2026-11-26 | 03 | MonteCarloParams.paths in the backtest? | Use the settings' paths; fixed 1,000 | Fixed BACKTEST_PATHS = 1,000; params is accepted for the uniform signature and not read | Grill Decision 2: 1,000 paths per evaluation date in the backtest, 10,000 (settings) for live targets. |
| 2026-11-26 | 02 | Where do the historical-target functions live, given the plan contract says app.valuation.domain.accuracy and task 03 runs in parallel? | Append to accuracy.py; a historical_targets package with one module per model | Package app.valuation.domain.historical_targets (trend_channel.py, record_high.py, common.py), one module per model like domain/models | Two parallel tasks appending to accuracy.py would conflict on rebase; per-model modules mirror domain/models and keep accuracy.py the scoring core. Ticket 03/04 import from historical_targets.<model>. |
| 2026-11-26 | 02 | What is the horizon_template argument of historical_targets_<model>? | A Horizon; the SellWindow | The SellWindow (parameter window: SellWindow); each date's horizon is Horizon.of(window, date, its close) | A Horizon is fixed to one last date and does not keep its SellWindow, so per-date window ends need the window itself; today's price on an evaluation date is its close (ADR 0044 update). |
| 2026-11-26 | 02 | How do the trend channel's rolling sums keep an exact fit at sigma 0, since cancellation in y^2 sums leaves about 1e-9 of noise? | Detrend globally; recompute per date when the sums give sigma below 1e-6; accept the noise | Dates whose sigma from the sums is below 1e-6 run the live trend_channel.run on their trailing slice | Exact for the degenerate case (08-02 pure exponential), no look-ahead, and real price series never reach it, so the vectorised path covers them; t and t^2 sums are exact int64. |
| 2026-11-26 | 02 | How are record high drawdown medians and ranks built per date? | Per-date loop; expanding sorted list when all dates share a trailing start, padded rows in blocks otherwise | Expanding sorted list (bisect.insort) when every trailing start is equal (Max or a clamped preset), else padded rows sorted per block of 2M cells | Drawdowns restart at each slice start, so fixed-length periods need per-slice rows; measured on 7,800 closes: Max 15 ms, 5Y 44 ms, 10Y 170 ms. |
| 2026-11-26 | 02 | Where do the per-model backtests live? | all in accuracy.py\|historical_targets/ package\|separate accuracy_* modules | historical_targets/ package | One module per model with shared common.py; 09-03 moves into it in its merge round (02-r1 S4) |
| 2026-11-26 | 02 | Doc-writer for 09-02? | now\|fold into 09-03's ADR doc step | fold into 09-03's ADR doc step | Domain-only; the backtest ADR covers both tasks |
| 2026-11-26 | 04 | Does Monte Carlo's backtest need the weekly stride to meet P1? | every date; weekly stride | every date (no stride) | Measured: projection with accuracy for all four models and the target source 0.29 s at 10,000 paths, 0.88-0.92 s at 50,000 (was 0.15/0.76 s without accuracy); near-flat 30-year series 0.30 s. Monte Carlo's backtest is ~115 ms of the ~145 ms accuracy cost. |
| 2026-11-26 | 04 | Is the target source's accuracy cached? | cache it under a weights-keyed entry; compute per request from the historical targets | compute per request; only per-model accuracy rides in the cached payload | ADR 0047 applies weights and target source per request and keeps them out of the key; the consensus backtest costs ~150 ms on 30 years, inside P1. A default model with its own targets reads its cached accuracy and runs no backtest. |
| 2026-11-26 | 04 | One evaluation plan or one per model (hard floors differ)? | one plan per model; one plan with hard floor 1 and per-model floor masks | one plan (hard floor 1); each model's accuracy drops dates below its own hard floor (settings' hard_floor, technical = score floor) | The consensus needs all models on the same dates; masking gives exactly the per-model plans' samples (Grill Decision 7). |
| 2026-11-26 | 04 | Where does a model's accuracy live in the cache? | new cached pair type; optional ModelResult.accuracy | ModelResult.accuracy (None without the check); RESULT_VERSION 3 with accuracy, RESULT_VERSION_WITHOUT_ACCURACY = 2 | Keeps the port and glossary ('one ModelResult per key') unchanged; v2 rows have the same payload shape, so accuracy-less entries keep their version. |
| 2026-11-26 | 04 | window_valuations does not call ProjectSymbol; how does it pass include_accuracy=False? | rewrite it on ProjectSymbol; leave it on model_runners | leave it: it never runs the accuracy check; ProjectSymbol gains include_accuracy (default True) | Same effect as the plan's contract with no change to 08's batch path (one price query for many Symbols). |
| 2026-11-26 | 04 | How to remove the trend-channel backtest's O(n^2) fallback on flat series? | vectorised direct fit per date; block-wise reference line plus noise-relative trust test | blocks of 128 dates subtract the exact fit of the block's first trailing slice; spread trusted when it clears the sums' rounding bound x1e6; surely-below-tolerance spreads become 0; only undecidable dates run the live model | Flat and near-flat 30-year series now ~20 ms (was 7.5 s); 30-year pure exponential ~20 ms; no look-ahead (reference uses data up to the block's first date). |
| 2026-11-26 | 04 | P1 headroom at 50,000 paths is ~6%: fix now or later? | leave\|faster order statistics now\|weekly stride | faster order statistics now | Spec 11 extends the same timing test; draw each date's needed order statistics directly (same distribution, allowed by ADR 0051); MAX_PATHS is a settings contract, not lowered |
| 2026-11-26 | 04 | How to widen the 50,000-path P1 margin (review 04-r1 #7)? | weekly stride for the Monte Carlo backtest; draw the needed order statistics directly; both | draw the six order statistics (ranks 100/101, 500/501, 900/901 of 1,000) exactly: sequential Beta draws of uniform order statistics mapped through the normal quantile (AS 241, equal to statistics.NormalDist.inv_cdf); plus vectorised SellWindow.end_dates for the plan and the historical targets | Same distribution as sorting 1,000 normals (tested against sorted draws), every date kept; 50,000 paths 0.88-0.93 s -> 0.81 s, 10,000 paths 0.29 s -> 0.19 s. The analytic log-normal test's bound moved from 3 to 4 standard errors: 72 checks at 3 SE fail for about one stream in five, and the new draws hit 3.26 on one median. |
| 2026-11-26 | 04 | How to tie the two cache result versions together (review 04-r1 #1)? | version pair; RESULT_VERSION_WITHOUT_ACCURACY = -RESULT_VERSION | -RESULT_VERSION, with a test that they differ | One bump moves both and they can never collide; the old version-2 rows are orphaned, which is harmless (no production caller asks without accuracy yet). |
| 2026-11-26 | 04 | Implementer role check flags docs after the repair squash | send back\|accept | accept | Docs are the doc-writer's checked commit folded in by the standing squash procedure; only the generated client conflicted |
| 2026-11-26 | 05 | Percent format: ticket shows 66.7 %, D00 says Dutch formatting | Dutch comma (66,7 %)\|dot (66.7 %) | Dutch comma | D00 decision 1 fixes nl-NL number formatting; the true minus and space are kept |
| 2026-11-26 | 06 | How to make the record-high historical targets fast for fixed-length and custom trailing periods: an exact method or the ADR 0051 weekly-stride fallback? | exact blocked shared-core method; weekly stride for non-Max periods; sliding order-statistics tree (Fenwick) in pure Python | exact blocked shared-core method | Blocks of about sqrt(slice length) neighbouring dates share one sorted core of drawdowns once the running max from the latest start passes every row's earlier max; each row merges only its fringe. Bit-identical to the old per-slice rows on GBM, falling and tied series; 9-54 ms on the 30-year fake (was 73-760 ms). No new dependency, no stride, accuracy semantics unchanged. |
| 2026-11-26 | 07 | Percent spacing in the comparison table: 66,7 % (spaced) or 66,7% (as formatPercent/formatFraction)? | no space\|space everywhere | no space | formatPercent, formatSignedPercent and formatFraction already print no space; D00 sets no spacing rule, so matching the existing formatters changes the fewest displays. |
| 2026-11-26 | 07 | n4 trend-channel score drift on long low-vol series: fix or document? | fix\|document bound in a test | document bound in a test | 09-04 block-local anchors already cut the drift from 6.7e-5 to 4.8e-9 points at 1e-5 vol (7,800 closes); a test now pins it below the live score's own noise floor. |
| 2026-11-26 | 07 | Accessible info tooltip without a new dependency? | own InfoTip button\|add radix tooltip | own InfoTip button | A new dependency is a hard stop; a focusable button with role=tooltip, hover/focus/click/Escape needs none. |
| 2026-11-26 | 07 | Implementer role check flags docs after the merge squash | send back\|accept | accept | Docs are the doc-writer's checked commit folded in by the standing squash; only format.ts conflicted |

## Leftovers

| What | Where | Why | Lines | Schema | Dependency |
| --- | --- | --- | --- | --- | --- |
| At 50,000 Monte Carlo paths the P1 projections sit at 0.80-0.85 s, almost all in the live Monte Carlo run (~0.72 s); the margin to 1 s is thin for spec 11's additions | backend/src/app/valuation/domain/models/monte_carlo.py; backend/tests/valuation/test_projection_timing.py | Outside 09-06 (record-high backtest only); the record-high backtest is now 9-54 ms on every period | 40 |  |  |
| InfoTip: tap-to-close on touch keeps hover open; keep tooltip in DOM with aria-describedby always; hoverable tooltip and global Escape (WCAG 1.4.13); drop aria-expanded; move to src/components when reused | frontend/src/features/valuation/InfoTip.tsx | 07-r1 non-blocking | 30 |  |  |
| code-area-map format.ts row misses formatFraction, formatInstantDate, formatMultiplier; manual says a tap closes the tooltip (not on touch) | docs/manual/code-area-map.md:19; docs/manual/valuation.md:92 | Mcleanup leftovers | 3 |  |  |
