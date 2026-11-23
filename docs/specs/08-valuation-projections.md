---
id: "08"
title: Valuation and projections
depends_on: ["03", "D02", "D08"]
prd_refs: [F16, F17, F18, F19, F20, F21, F33, F35, F36, A3, A4, A10, P1, P2]
modules: [valuation, marketdata]
---
# 08 — Valuation and projections

> Grilled on 2026-11-23; see Grill Decisions.

## Problem Statement

The owner judges whether an ETF is expensive or cheap by looking at charts. That takes time, the answer depends on which period the chart shows, and it gives no number to put in a limit sell order. There's no link between how soon the money is needed and the price to aim for.

## Solution

For any symbol, **analysis period** and **sell window**, the app runs four models and shows low / fair / high **target prices** at the end of the window, plus a **valuation score** from −100 to +100 and a label: **overpriced, on price or underpriced** (F16–F19).

- **Symbol screen:** a price chart over the analysis period with each model's low / fair / high projected to the end of the window (switchable per model) and the **target source**'s result highlighted (F17). A comparison table lists each model's targets and score side by side, with the target source in a final row (F18). A gauge shows the score and label (F19). The advice notice is shown (F35).
- **Target source setting:** a weighted consensus (equal weights by default; Monte Carlo weight 0 in the score) or one default model (F20). It applies everywhere, including the withdrawal plan (spec 10).
- **Period and window:** changing either recalculates without a full page reload. Choosing a window suggests a period (defaults: up to 1 month → 1Y, up to 6 months → 3Y, up to 2 years → 5Y, longer → Max), which the owner can override (F21).
- **Speed:** a live projection finishes in under 1 s on a 30-year series (P1). Results are cached per (symbol, model, period, window, parameters, last price date).
- The **Dashboard** gets a labels tile: each ETF's current label for its suggested period.

The accuracy column (F22) is added by spec 09.

## Models

As in the functionality PRD. Defaults are editable in settings. *t* is the sell window length. Adjusted daily closes throughout.

| Model | Low / fair / high | Score |
| --- | --- | --- |
| Log-linear trend channel | Fit log(price) ~ time over the period; σ = spread of log prices around the line. Fair = trend at end of window; low / high = fair × e^(∓kσ), k = 1. | z = distance of today's price from the trend in σ; score = z × 50, capped at ±100. |
| Monte Carlo (GBM) | Daily drift and volatility from the period's log returns; 10,000 paths to end of window with a seeded generator; low / fair / high = 10th / 50th / 90th percentile; also the chance of touching the high at any point in the window. | None (weight 0 in the score consensus). |
| Record high / drawdown | Fair = today's price grown at the period's annual growth rate over *t*; high = the period's record high grown at the same rate; low = fair × (1 − median drawdown in the period). | Today's drawdown from the period's high, ranked against the period's drawdowns: at the high = +100, at the deepest drawdown = −100. |
| Technical indicators | Windows up to 3 months only: low / fair / high = lower / middle / upper Bollinger band (20 days, 2σ) on the last day. Longer windows: no targets. | Average of distance from the 200-day average, Bollinger %B and RSI(14), each scaled to ±100. |

The consensus averages only the models that give a value, re-weighting the rest. If the target source is a single model with no value for the window, the app falls back to the consensus and says so.

## User Stories

1. As the owner, I want to open a symbol and see low / fair / high target prices for my chosen sell window, so that I have numbers for a limit sell order.
2. As the owner, I want the high target shown as the suggested limit sell price, so that I know what to enter at the broker.
3. As the owner, I want to pick an analysis period from presets (6M, 1Y, 3Y, 5Y, 10Y, Max) or custom dates, so that I control what history the models learn from.
4. As the owner, I want to set the sell window in weeks, months or years from today, so that targets match when I need the money.
5. As the owner, I want a period suggested when I choose a window, so that I get a sensible default without thinking about it.
6. As the owner, I want to override the suggested period, so that I can test a different view.
7. As the owner, I want the chart, targets, score and label to update without a page reload when I change the period or window, so that comparing views is quick.
8. As the owner, I want a price chart over the analysis period with each model's low / fair / high bands projected to the end of the window, so that I see the projections against the history.
9. As the owner, I want to switch each model on and off in the chart, so that I can focus on one or compare a few.
10. As the owner, I want the target source's result highlighted in the chart, so that the suggestion stands out.
11. As the owner, I want a comparison table of each model's low / fair / high and score side by side, so that I see where they agree and disagree.
12. As the owner, I want the target source's values in the table's final row, so that the suggestion is next to its inputs.
13. As the owner, I want a gauge showing the valuation score with the label overpriced / on price / underpriced, so that I see at a glance whether this is a good moment to sell.
14. As the owner, I want the log-linear trend channel, so that fair value follows the long-term trend.
15. As the owner, I want the Monte Carlo model's chance of touching the high at any point in the window, so that I know how likely my limit order is to fill.
16. As the owner, I want the record high / drawdown model, so that a price near its record reads as expensive and a deep drawdown as cheap.
17. As the owner, I want technical indicators for short windows, so that recent momentum counts when I sell soon.
18. As the owner, I want models that give no value for a window shown as "no value" with the reason, so that a gap is never mistaken for zero.
19. As the owner, I want the consensus to re-weight across the models that do give a value, so that a missing model doesn't drag the result.
20. As the owner, I want to choose between a weighted consensus and one default model as the target source, so that I can trust the method I prefer.
21. As the owner, I want to set the per-model weights in the consensus, so that I can lean on the models I trust.
22. As the owner, I want a fallback to the consensus, with a notice, when my default model gives no value for the current window, so that I always get a suggestion and know why it changed.
23. As the owner, I want to edit the label thresholds (default ±33), so that "overpriced" means what I think it means.
24. As the owner, I want to edit each model's parameters (k, number of paths, Bollinger length and width, RSI length, moving-average length), so that I can tune them.
25. As the owner, I want to edit the period suggested for each window range, so that the defaults fit how I sell.
26. As the owner, I want the target source setting to apply everywhere, including the withdrawal plan, so that the app never gives two different answers.
27. As the owner, I want a warning when the period holds too few data points for a model, so that I don't trust an unstable projection.
28. As the owner, I want the notice "estimates based on historical prices, not investment advice" on the Symbol screen, so that I remember the limits of the numbers.
29. As the owner, I want the Symbol screen usable in under a second, even after changing the period or window, so that exploring stays quick.
30. As the owner, I want the same inputs to always give the same results, including Monte Carlo, so that numbers don't jump between page loads.
31. As the owner, I want results recalculated when a new daily close arrives, so that targets reflect the latest price.
32. As the owner, I want a labels tile on the Dashboard showing each ETF's current label, so that I see which funds are expensive without opening each one.
33. As the owner, I want the data age shown when prices are stale (F9), so that I know the projections may be out of date.
34. As the owner, I want a table alternative to the chart, so that I can read the bands without the chart (Q9).

## Implementation Decisions

- **Module `valuation`.** Models are pure functions in `valuation.domain`: price series + period + window + parameters in, targets and score out. No I/O, no clock, no global randomness (A3). Monte Carlo takes a seeded `numpy.random.Generator` passed in, and the seed is derived from the inputs, so results repeat.
- **Numbers (A10).** Models compute in floats internally. Results are converted to decimal Money (prices) and integer or decimal scores at the boundary, under the rounding policy from 00a.
- **Inputs.** Adjusted daily closes come through the published `marketdata` application interface (A6), as one series per symbol and period, loaded in a single query (P2).
- **Value objects.** AnalysisPeriod (preset or custom DateRange), SellWindow (weeks, months or years), TargetPrices (low ≤ fair ≤ high, enforced at construction), ValuationScore (−100…+100, enforced), ValuationLabel, ModelResult (targets optional, score optional, warnings).
- **Consensus.** A pure function over model results and weights: averages only models with a value, re-weights the rest, Monte Carlo weight 0 in the score. The target-source resolution, including the fallback-with-notice, is domain logic.
- **Settings owned (aggregate `ValuationSettings`).** Target source (consensus or one model), per-model weights, label thresholds, model parameters, the period suggestion per window range, minimum data points per model. Edited in a Valuation section of the Settings screen from spec 01. A settings change publishes `ValuationSettingsChanged`.
- **Use cases.** `ProjectSymbol` (live projection for symbol, period, window) and `SuggestPeriod`. Read only, no aggregate change (A4).
- **Published interface.** Other modules (spec 10's withdrawal plan) get target-source results and labels for a symbol and window only through `valuation`'s application interface. The interface also offers a seeded GBM path simulation over a symbol's or portfolio's Max-period returns, so spec 11's longevity projection reuses the same Monte Carlo code instead of writing it twice (A6: no module imports `valuation.domain` directly).
- **Hybrid cache.** Results stored in the `valuation` schema, keyed on (symbol, model, period, window, parameters hash, last price date). A new close or a parameter change makes old entries unreachable. Precompute by the daily job is added in spec 12.
- **Label tracking and events.** The current label per symbol for its suggested period is stored in the `valuation` schema. When it changes, `ValuationLabelChanged` (symbol, old label, new label) is written to the outbox (A7), for the alert in spec 12.
- **API (under `/api/v1`).** Projection for symbol, period and window (all models, consensus, target-source result, warnings, chart series, data age); suggested period for a window; current labels for all symbols; read and update valuation settings.
- **Screen.** The Symbol screen (F33): period and window pickers, ECharts price chart with bands and toggles plus a table alternative, comparison table, gauge with label, notice (F35). TanStack Query keys follow the API inputs, so a change recalculates without a reload (F21). No calculations in the UI (A11).
- **Dashboard.** A labels tile, one row per symbol.
- **Projection timing (P1).** The timing test harness from 00b is wired to `ProjectSymbol` for all four models over the Max period and the longest window. Specs 09 and 11 add the accuracy check and longevity Monte Carlo to it.

## Testing Decisions

A good test gives a model a price series with a known answer and checks the targets and score, never re-deriving them the way the code does.

- **Seam 1, model functions (proposed — confirm in grill).** Each model tested directly on synthetic series with hand-worked answers: a pure exponential series (trend channel fair = the series extended, σ = 0), a series with one known drawdown, a flat series (Bollinger bands collapse), a known RSI example from a published reference, a GBM with zero volatility (all percentiles equal the drift path).
- **Seam 2, `ProjectSymbol` with fakes (proposed — confirm in grill).** Consensus, re-weighting, fallback with notice, too-few-data warnings and caching tested through the use case with a fake price-series interface and a fake cache.
- **Property-based.** For any valid series and window: low ≤ fair ≤ high; score within −100…+100; consensus with equal weights lies between the lowest and highest model value; same inputs give the same outputs (Monte Carlo included).
- **Integration.** Cache repository and label store against a real database.
- **API.** Projection, labels and settings endpoints through the whole backend, including the session check.
- **Performance.** The projection timing test (P1) on a 30-year fake series, in the full gate.
- **End-to-end, journey 2.** Log in, open a symbol, choose a window, see the suggested period, change the period, see the four models, targets and label update.
- **Mutation.** Valuation domain code is the main target of the 70% mutation gate.

## Acceptance Criteria

- [ ] For a symbol, period and window, the four models each give low / fair / high (or "no value" with the reason) and a score where the model has one, as the Models table defines.
- [ ] Hand-worked examples for each model match exactly (after rounding).
- [ ] Monte Carlo shows the chance of touching the high, and repeats exactly for the same inputs.
- [ ] Technical indicators give targets only for windows up to 3 months.
- [ ] The consensus re-weights across models with a value; the default-model fallback shows a notice.
- [ ] The gauge shows the target source's score and label with editable thresholds (default ±33).
- [ ] Choosing a window suggests a period by the editable rule; the owner can override it.
- [ ] Changing the period or window updates chart, table, gauge and label without a page reload.
- [ ] The chart shows each model's bands with on/off toggles, the target source highlighted, and a table alternative.
- [ ] A too-few-data warning appears when the period is shorter than a model's minimum.
- [ ] All valuation settings are editable in Settings and apply everywhere.
- [ ] The advice notice is shown on the Symbol screen.
- [ ] Property tests pass: low ≤ fair ≤ high, score within −100…+100, determinism.
- [ ] The projection timing test passes in under 1 s on a 30-year fake series.
- [ ] A label change writes `ValuationLabelChanged` to the outbox.
- [ ] The Dashboard shows each ETF's current label.
- [ ] E2E journey 2 passes.
- [ ] Every endpoint requires a session.

## Out of Scope

- Accuracy check per model (spec 09).
- The withdrawal plan's use of targets and labels (spec 10).
- Longevity Monte Carlo (spec 11).
- Daily precompute of results and label-change notifications (spec 12).
- Symbol search, price history and quotes (spec 03).

## Open Questions for the Grill

1. **Which "today's price" do the models use:** the last close or the delayed quote? *Recommended:* the last close, so results only change once a day and the cache key stays simple. The quote is shown next to it.
2. **σ in the trend channel:** standard deviation of log-price residuals? *Recommended:* yes, the residuals of log(price) around the fitted line.
3. **Annual growth rate in the record high model:** the CAGR between the period's first and last close, or the trend-channel slope? *Recommended:* CAGR between first and last close, so the models stay independent.
4. **Scaling the three technical scores to ±100.** *Recommended:* 200-day distance: ±20% → ±100, capped; %B: (%B − 0.5) × 200, capped; RSI: (RSI − 50) × 2.5, capped (RSI 90 → +100, RSI 10 → −100).
5. **Minimum data points per model** for the too-few-data warning. *Recommended:* trend channel and record high 250 closes, Monte Carlo 60, technical indicators 200 (the 200-day average).
6. **Monte Carlo seed.** *Recommended:* derived from (symbol, period, window, last price date), so results repeat and change only when the inputs do.
7. **Window input.** Free number + unit, or presets? *Recommended:* number + unit (weeks, months, years), with a few presets, and "the longest window" for P1 fixed at 5 years.
8. **Which period does the Dashboard labels tile use?** *Recommended:* the period suggested for a 1-month window (1Y), matching the plan's limit price window.

## Grill Decisions

Grilled on 2026-11-23. These override conflicting lines above. For each open question the draft's own recommendation was taken.

1. **Today's price is the last close.** Every model uses the last adjusted close as "today's price"; the delayed quote is shown beside it on the Symbol screen but never enters a model. Results change at most once per trading day, and the cache key stays (symbol, model, period, window, parameters, last price date).
2. **σ in the trend channel** is the standard deviation of the residuals of log(price) around the fitted line (population form, ddof = 0; proposed — owner to confirm at plan review).
3. **Growth rate in the record high model** is the CAGR between the period's first and last close, with years = calendar days ÷ 365.25 (the ÷ 365.25 convention is proposed — owner to confirm at plan review).
4. **Technical score scaling:** 200-day distance (price ÷ 200-day average − 1) of ±20 % → ±100; %B: (%B − 0.5) × 200; RSI: (RSI − 50) × 2.5; each capped at ±100, then averaged. RSI uses Wilder smoothing (first value a simple average); Bollinger uses the population standard deviation; a flat series gives %B 0.5 and RSI 50, so its score is 0 (these edge rules proposed — owner to confirm at plan review).
5. **Minimum data points:** trend channel 250, record high / drawdown 250, Monte Carlo 60, technical indicators 200, all editable. Below the minimum the model still runs where its maths allows and carries a too-few-data warning; only below a hard floor (trend channel 3 closes, record high 2, Monte Carlo 3, Bollinger 20, RSI 15, 200-day average 200) does it give "no value" with the reason (proposed — owner to confirm at plan review).
6. **Monte Carlo seed** is derived from (symbol, period, window, last price date): SHA-256 of a canonical string, first 8 bytes as an unsigned integer. The derivation is a pure domain function; the use case builds `numpy.random.default_rng(seed)` (PCG64) and passes the generator in. numpy is pinned exactly so a seed keeps giving the same numbers (hashing details and pin proposed — owner to confirm at plan review).
7. **Window input:** a number plus a unit (weeks, months, years), from 1 week to 5 years. The preset list is fixed: **1M, 3M, 6M, 1Y, 2Y, 5Y**, each shown with the period the editable rule suggests (defaults 1M → 1Y, 3M → 3Y, 6M → 3Y, 1Y → 5Y, 2Y → 5Y, 5Y → Max). Spec 12 precomputes exactly these presets, so a change to the list is a contract change with 12. The longest window, used by the P1 timing test, is 5 years. The D08 design fixes the controls.
8. **Dashboard labels tile** uses the period suggested for a 1-month window (1Y by default), the same window the withdrawal plan's limit price uses.
9. **Test seams.** Seam 1: the pure domain functions (each model function, the consensus and target-source resolution, period suggestion, window and period resolution, seed derivation) on synthetic series with hand-worked answers. Seam 2: `ProjectSymbol` with a fake price-series source, fake settings repository and fake cache (consensus, re-weighting, fallback notice, too-few-data warnings, caching). Plus property tests (Hypothesis) on every model, integration tests for the repositories against a real database, API tests through the whole backend under the N+1 detector, the P1 timing test, and E2E journey 2.
10. **No mutation testing.** 00b dropped the mutation gate (lean scope: no mutation); the "Mutation" line under Testing Decisions no longer applies.
11. **Window and period conventions (proposed — owner to confirm at plan review).** The window is counted from the last price date: window end = last price date + the window in calendar weeks, months (day clamped to month end) or years. "Up to N months" comparisons (period suggestion, the technical 3-month limit) use nominal days: week 7, month 30.4375, year 365.25. Growth over *t* uses t = (window end − last price date) in days ÷ 365.25. Monte Carlo steps = weekdays after the last price date up to and including the window end. Presets resolve against the last price date (1Y = the year ending on it); Max starts at the first stored close. A custom period may not end after the last price date; the models learn from the custom range and still project from the last close.
12. **Record high / drawdown definitions (proposed — owner to confirm at plan review).** Daily drawdown = 1 − close ÷ running maximum since the period start. Median drawdown = the median of the daily drawdowns over the period (days at a record included). Score = 100 − 200 × F, where F = (days with drawdown below today's) ÷ (days with drawdown below the period's deepest); +100 at a record, −100 at the deepest drawdown, +100 when the period never fell.
13. **Consensus and target source (proposed — owner to confirm at plan review).** Consensus targets are the weighted mean of low, fair and high over models with targets (Monte Carlo counts with its weight); the consensus score is the weighted mean over models with a score (Monte Carlo always 0). Models with no value drop out and the remaining weights are re-normalised; if no weight remains the consensus has no value. With a default model, targets and score fall back to the consensus independently, each with its own notice (Monte Carlo as default: its targets, the consensus score, a notice).
14. **Rounding at the boundary (proposed — owner to confirm at plan review).** Target prices 4 dp (ADR 0004 price rule) via `from_model_float`; scores are integers −100…+100 (half-even); the label is taken from the rounded score so the gauge and label always agree (score > upper threshold overpriced, < lower threshold underpriced, else on price); probabilities are decimal ratios at 4 dp.
15. **Label store in 08, label-change event published by 12.** This overrides the acceptance line "A label change writes `ValuationLabelChanged` to the outbox" and the Implementation Decision that 08 writes it. 08 defines the `ValuationLabelChanged` event type (symbol, old label, new label, score, last price date) in `valuation`'s published interface and builds the label store: a `ValuationLabelBoard` aggregate holding the current label and score per symbol for the 1-month window with its suggested period. One command, `RefreshValuationLabels`, recalculates the board for a set of symbols from one batch load and stores the result; it publishes **no** event, and a symbol's first label is stored silently. 08 runs it on marketdata's `PricesUpdated` (that symbol) and on its own `ValuationSettingsChanged` (all symbols) so the Dashboard tile stays current. Live projections (`ProjectSymbol`) never touch the board and never publish `ValuationLabelChanged`. Spec 12 extends the daily recalculation: it adds an "announced label" field to the board and publishes `ValuationLabelChanged` (net of catch-up gaps), plus the precompute and `ValuationsRecalculated`; it adds no second label table. Labels cover every added symbol. (Board name and triggers proposed — owner to confirm at plan review.)
    `ValuationSettingsChanged` is published by 08 through the outbox on every settings update; consumers are 10 (recalculate the plan), 12 (rerun the precompute) and 08 itself (refresh the label board).
16. **Cache (proposed — owner to confirm at plan review).** One `projection_cache` table in the `valuation` schema: key (symbol, model, period, window, parameters hash, last price date, result version), JSONB payload. Parameters hash = SHA-256 of the model's parameters as canonical JSON. Bumping the result version (spec 09 adds accuracy) makes old rows unreachable without a migration. No eviction in this spec. Consensus and target source are recomputed per request from the cached model results (cheap).
17. **Numerics:** numpy only (named in the stack PRD); no pandas or scipy in this spec (proposed — owner to confirm at plan review).
18. **Batch price reads.** Labels and the published interface need closes for many symbols at once without N+1. Spec 03's published interface provides them: `adjusted_close_series_batch(symbol_ids, period)`, `added_symbol_ids()`, and `PricesUpdated` also after a completed backfill (aligned with 03's plan at planning).
19. **API paths (proposed — owner to confirm at plan review):** `GET /api/v1/valuation/symbols/{symbol_id}/projection`, `GET /api/v1/valuation/suggested-period`, `GET /api/v1/valuation/labels` (cursor-paginated), `GET` and `PUT /api/v1/valuation/settings`. All require a session.
20. **Published interface for 10, 11 and 12.** `valuation.application.api` offers `window_valuations(symbol_ids, window)` (one batch call: per symbol score, label, high target and the suggested period used, plus the current label thresholds), `current_labels()`, and `simulate_gbm(GbmSimulationRequest(daily_values, start_value, monthly_withdrawal, paths, horizon_months, seed))` returning annual drift and volatility and the months paid per path, so spec 11 can run it on the holdings-weighted portfolio series. The same domain GBM primitive serves the Monte Carlo model. Exact signatures: plan 08, "Contracts with other specs".
21. **P1 timing test** is an ordinary pytest test (00b Grill Decision 3) that runs `ProjectSymbol` on a 30-year fake series, Max period, 5-year window, all four models, with the database replaced by in-memory fakes; it runs in every `make check`. Specs 09 and 11 extend it.
22. **Slicing.** The vertical path (domain core, trend channel, consensus, `ProjectSymbol`, API, Symbol screen) lands first with one model; the other three plug in through a per-model module each; settings, cache, labels and the Dashboard tile follow. See plan 08.

## Further Notes

- This is the heart of the app and the most complex spec: the implementer runs on Opus (W12).
- The models give estimates from historical prices. They can give false confidence; the accuracy check (spec 09), the side-by-side table and the advice notice are the mitigations.
