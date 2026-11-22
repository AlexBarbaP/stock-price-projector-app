---
id: "08"
title: Valuation and projections
depends_on: ["03", "D02", "D08"]
prd_refs: [F16, F17, F18, F19, F20, F21, F33, F35, F36, A3, A4, A10, P1, P2]
modules: [valuation, marketdata]
---
# 08 — Valuation and projections

> Draft synthesised from the PRDs. Not grilled yet (W2). Status and readiness live in docs/BACKLOG.md.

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

## Further Notes

- This is the heart of the app and the most complex spec: the implementer runs on Opus (W12).
- The models give estimates from historical prices. They can give false confidence; the accuracy check (spec 09), the side-by-side table and the advice notice are the mitigations.
