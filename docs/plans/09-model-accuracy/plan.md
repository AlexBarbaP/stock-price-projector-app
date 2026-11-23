# Plan: 09 Model accuracy check

**Spec:** [docs/specs/09-model-accuracy.md](../../specs/09-model-accuracy.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

Builds on plan 08's shared contract (value objects, model functions, consensus, `ProjectSymbol`, projection cache). The scoring core lands first, then the historical targets per model in two parallel tasks, then the projection extension (API, cache version, timing), then the Accuracy column.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Accuracy per model and for the target source in the projection, within the P1 budget, shown in the comparison table | 1450 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | accuracy-scoring | Evaluation dates, hit rate, median error and accuracy result | — | complex | | | 250 | M1 |
| 02 | backtest-trend-record | Historical targets for the trend channel and record high models | 01 | complex | | | 350 | M1 |
| 03 | backtest-mc-technical | Historical targets for the Monte Carlo and technical indicators models | 01 | complex | | | 300 | M1 |
| 04 | accuracy-in-projection | Accuracy per model and target source in `ProjectSymbol`, API, cache and timing test | 02, 03 | complex | | | 300 | M1 |
| 05 | accuracy-column | Accuracy column in the comparison table and journey 2 extension | 04 | standard | ✓ | | 250 | M1 |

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
