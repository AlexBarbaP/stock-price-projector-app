# Valuation

The projection endpoint is read-only: it projects a Symbol's price to the end of a sell window and stores nothing but its cache. The settings endpoints read and replace the stored Valuation settings. Every call needs a logged-in session. The Symbol page shows the same numbers on screen (see [On the Symbol page](#on-the-symbol-page)).

## Projection

`GET /api/v1/valuation/symbols/{id}/projection`

It runs the four models on the Symbol's stored closes and returns, for the chosen analysis period and sell window:

- One entry per model (trend channel, Monte Carlo, record high, technical) with its Target prices (low, fair, high), its Valuation score and any warning. All four models are built.
- The Consensus: the weighted average of the models that have a value, and which models it used.
- The Target source: what the suggested targets and score come from, by default the Consensus. If the Default model has no value, the answer falls back and carries notices saying so.
- `accuracy`, on each model and on the Target source: how the targets fared on past dates in the analysis period, for the same sell window (see below).
- `target_source` also carries `high_vs_last_close` (the High target against the last close as a ratio, `high / last close - 1`, 4 decimals, so 0.0660 is +6,60%; null without targets) and `summary`, one sentence on where the targets and score come from. The first case that applies wins: every weight is 0; a weighted model gives no targets for the window (the others are re-weighted); weighted models have too few data points in the analysis period (a custom period is named by its dates); otherwise the weighting (equal weights or your weights, Monte Carlo not in the score, models left out by weight 0). With a Default model it names the model, or says why the answer fell back to the Consensus (no value, or no score). The wording can change as the screens do; show it as written. "Consensus of N models" still counts the models that had a value.
- `history`: the closes in the analysis period.
- `bands`: low, fair and high lines from the last price date to the end of the sell window, per model and for the Target source.
- `currency`: the Symbol's currency (ISO 4217), the currency of the targets, bands and history.
- `label` on each model entry: the label of its score under the stored thresholds (overpriced, on price or underpriced); null when the model has no score.
- `thresholds`: the stored Label thresholds (`lower` and `upper`) the label was drawn with, so the screen can place the gauge ticks.
- `data_age_seconds`: the Data age of the last close, counted from its Session close (17:30 Europe/Amsterdam), in whole seconds, never negative.

Parameters:

| Parameter | Meaning |
| --- | --- |
| `window`, `window_unit` | Sell window: a whole number and `weeks`, `months` or `years`. Default 1 month. From 1 week to 5 years. The number must be from 1 to 260 and the window at most 5 years; otherwise the API answers 422. |
| `period` | Analysis period preset: 6M, 1Y, 3Y, 5Y, 10Y or Max. A missing period means the suggested period for the window. |
| `from`, `to` | A custom analysis period instead of a preset. Give both. |

With no `period`, `from` or `to`, the period suggested for the window applies; the response shows it as `suggested_period`. `period_preset` is empty for a custom period. Asking for the same inputs twice gives the same answer.

A model with too few closes for its hard floor gives no value and a reason such as "have 4, need 250". A model with at least its floor but fewer closes than its minimum points still answers, with a too-few-data warning (see the model sections below).

### Problems

- 404: the Symbol does not exist, or it has no prices yet.
- 422: the window is outside 1 week to 5 years, a preset is given together with `from` or `to`, only one of `from` and `to` is given, or the custom period ends after the last price date or holds no closes.
- 401: no session.

### Accuracy

Each model entry and the target source carry an `accuracy` object with `status` and `min_samples` (the required number of dates, 20, always present):

- `measured`: `hit_rate` (share of past dates on which the price reached the high target within the window, 0 to 1), `median_error` (signed: negative means the fair target was too high, positive too low) and `median_abs_error`, all ratios rounded to 4 decimal places, and `samples` (the number of dates scored).
- `not_enough_history`: fewer than the required number of past dates could be scored; `samples` says how many and `min_samples` how many are required (20), so a screen can say "13 of 20". The rates are empty.
- `not_applicable`: the model gives no targets for this window, with a `reason`. The technical model gives none for windows over 3 months, so it always reads not applicable there.

The target source's accuracy is that of the Default model when it gives its own targets, and otherwise that of the Consensus. It is computed on every request; the models' accuracy is cached with their results.

### Caching

After each daily price update (and each settings change) the app precomputes every sell window preset at the suggested period for every Symbol, so the first Symbol page load afterwards is served from the cache and is fast. Saving settings recomputes them all, which can take a while with many Symbols or high Monte Carlo path counts. Cached results of a Symbol with an older last price date are deleted. Projections are cached per model. A model is recomputed when the last price date, that model's parameters or its minimum points change. Weights, thresholds, target source, period rule and data age apply instantly, with no recompute. The target source's accuracy is the exception: it is recomputed on every request (when the Consensus is the source, its backtests cost tens of milliseconds on any analysis period of a 30-year series; a full projection stays under 1 s, almost all of it the live Monte Carlo), because the weights are not in the cache key.

## Suggested period

`GET /api/v1/valuation/suggested-period?window=&window_unit=` returns `{ "period": "3Y" }`, the analysis period the Period suggestion rule gives for the window. By default up to 1 month gives 1Y, up to 6 months 3Y, up to 2 years 5Y, longer gives Max. An invalid window is a 422.

## On the Symbol page

Open a Symbol from the Symbols list. The valuation sits under the price chart. Every figure comes from the projection endpoint above; the screen computes nothing itself. All four models (trend channel, Monte Carlo, record high and technical) have values today.

### Sell within and analysis period

- **Sell within**: type a whole number, pick weeks, months or years, or press a preset (1M, 3M, 6M, 1Y, 2Y, 5Y). The default is 1 month. The window runs from 1 week to 5 years (the number is from 1 to 260).
- **Analysis period**: presets 6M, 1Y, 3Y, 5Y, 10Y and Max. A hint under the buttons says which period is suggested for the window (for example "Suggested for a 1-month window: 1Y"). Until you pick one yourself, the suggested period applies and its button is pressed. Changing the window drops your choice and goes back to the suggestion.
- **Custom**: opens From and To dates; press Apply. Both dates are needed. If the period ends after the last price date or holds no closes, the screen shows the error from the API. With a Custom period that ends before the last price date, the score still compares today's price (the last close) with the trend, and the bands start at today's price.

While new numbers load, the previous ones stay in place and the summary, chart and table show a placeholder.

### Summary

- A **label** (Overpriced, On price or Underpriced) with the Valuation score (a minus sign for negative values) and a gauge from -100 (cheap) to +100 (expensive). The two ticks mark your stored Label thresholds (the projection's `thresholds`), and the numbers under the gauge show them. The label badge and the score marker use the label's colour, one for Overpriced, On price and Underpriced; the text always names the label. With no score the label reads "No label" in plain text.
- **Suggested limit sell price**: the High target, with "by" the end of the sell window, then the Fair and Low targets. If the targets have no value you see "No targets for this window".
- **Source line** under it: "Default model: <name>" when the Default model gave the targets, or "Consensus of N models" when they come from the Consensus. When the Default model had no value the line reads "Consensus of N models (fallback from <model>)", and a warning explains why.

### Comparison table

One row per model with Low, Fair, High and Score, and a final highlighted row for the source of the targets.

- A model with no value shows "No value" and the reason, for example "have 4, need 250".
- "adds targets only" under a model name means it gives targets to the Consensus but no score.
- Monte Carlo shows targets and "Chance to touch high", never a score. Low, fair and high are the 10th, 50th and 90th percentiles of many simulated prices at the window end. The chance is the share of simulated paths that reach the High target at some step after today (today's price does not count). The same inputs always give the same numbers.

#### Accuracy columns

After Score the table has three columns, **Hit rate**, **Median error** and **Samples**, on every model row and on the final row for the source of the targets. They show how well the model would have done on the Symbol's own past for the chosen window length. The figures come from the API; the screen computes nothing.

- **Hit rate**: the share of past dates where the high target was reached within a window of the same length, shown as a Dutch percentage with one decimal, for example "66,7%".
- **Median error**: the typical signed distance between the fair target and the actual price at the window end, with a sign and a true minus sign, for example "−2,8%". The value opens a tooltip with "Median absolute error" as a percentage: hover it, tab to it (keyboard focus) or tap it; Escape closes it.
- **Samples**: how many past dates the two figures rest on.
- **Not enough history (N)**: fewer than 20 samples (N is the number found) is too few to trust. The three cells merge into this text instead of showing figures.
- **n/a**: the model has no accuracy for this window, with the reason under it. For the technical model this is the case for windows over 3 months; the reason shows once, in the row's targets cells, not again in the accuracy cells.
- The **ⓘ** icon next to "Hit rate" explains both measures; it opens by hover, keyboard focus or tap (a click or tap pins it open or closed, Escape closes it): "Hit rate: share of past dates where the high was reached within the same window length. Median error: typical distance between the fair target and the actual price at window end (below zero: the fair target was too high)."
- The values refresh when you change the sell window or the analysis period, like the rest of the table.

### Trend channel model

In plain words: it fits a straight line to the logarithm of the closes (an exponential trend) and draws a channel around it.

- **Targets**: Fair is the trend extrapolated to the end of the sell window; Low and High lie k residual standard deviations (`trend_channel_k`) below and above it.
- **Score**: today's close against the trend at the last price date, in standard deviations times 50, capped at -100 and +100. If the closes follow the trend exactly (no spread), the score is 0 when today's close is on the trend (within 1e-9 in log terms) and +100 or -100 when it is above or below it.
- It needs at least 3 closes; fewer gives no value. With fewer than its minimum points (default 250) it still answers but warns of too little data.

### Monte Carlo model

In plain words: it simulates many possible price paths from the period's drift and volatility.

- **Targets**: the 10th, 50th and 90th percentiles at the window end, and the chance to touch the High target (rounded to 4 decimals). The same inputs always give the same numbers.
- **Score**: none, and weight 0 in the score.
- It needs at least 3 closes; fewer gives no value. With fewer than its minimum points (default 60) it still answers but warns of too little data.

### Technical model

The technical model gives Bollinger-band targets for windows up to 3 months; for longer windows it shows "No targets for windows over 3 months". Its score combines the distance from the 200-day average, %B and RSI. It needs 20 closes for targets and 200 (the moving average length) for the score; with 20 to 199 closes it adds targets only and warns that there is too little data for a score. Its minimum points setting must be at least that score floor, and the API refuses a lower value. Today's close counts as the newest value. If the lower Bollinger band is 0 or below, it gives no targets.

### Chart

The price history of the analysis period, then from "Today" (a vertical marker at the last price date) projected bands to the end of the window: a shaded low-to-high range and a dashed fair line per model. The price axis shows prices with 2 to 4 decimals and Dutch grouping ("€ 12.000,00"), and the chart uses the shared chart look. The Target source band is drawn in the foreground colour. The legend above the chart has one checkbox per model, each with its colour; untick one to hide its band (it also leaves the table below). **Show as table** swaps the chart for a table of the same bands (band, from, to, start price, low, fair, high); press it again to go back.

### Warnings and data age

- While new numbers are being recalculated, the previous data age and warnings are hidden; they return with the new numbers.
- Amber boxes above the summary list warnings: notices about the Target source (such as the fallback) and each model's own warnings.
- A badge shows "Last close" with its age. It also shows **Stale** when the price data is stale, the same flag the Symbol header uses (see [Symbol screen](symbol-screen.md)); the screen applies no rule of its own.

### Not investment advice

The page always ends with: "Estimates based on historical prices, not investment advice." The bands are model output from past prices, not a promise.

## Record high model

In plain words: it assumes the price keeps growing at the rate it grew over the analysis period (the compound yearly rate), and looks at how far below its record the price usually sits.

- **Fair**: today's price grown at that rate to the end of the sell window.
- **High**: the period's record high (or today's price if that is higher) grown the same way.
- **Low**: Fair reduced by the median daily drawdown, the usual distance below the running record.
- **Score**: from +100 (today's price is at a record, so expensive) down to -100 (as far below its record as the deepest dip of the period, so cheap). It is +100 if the price never fell in the period. The score ranks today's dip against the period's days: the share of days that dipped less than today.
- It needs at least 2 closes; fewer gives no value. With fewer than its minimum points (default 250) it still answers but warns of too little data. It gives no value if the growth rate runs out of range.

## Settings

The Valuation settings (Target source, weights, Label thresholds, Period suggestion rule, model parameters, minimum points per model) are stored and editable in Settings, under Valuation (see [Valuation settings screen](#valuation-settings-screen)), or through the API. Until the first save the defaults apply, and the next projection uses whatever is stored.

### Valuation settings screen

Open **Settings** and choose **Valuation**. One card shows the stored settings (or the defaults before the first save). **Save valuation settings** at the bottom sends the whole form; **Reset to defaults** next to it restores the defaults (see the reset endpoint below) and shows the same "Settings saved" toast. While the settings load the card shows grey rows; if they cannot be loaded it shows "Could not load the Valuation settings."

- **Target source**: two radio cards, **Consensus** (weighted average of the models that give a value) and **Default model** (one model drives targets and score; it falls back to the Consensus, with a notice, when it gives no value).
  - With Consensus, a **weights table** lists the four models, each with a colour swatch and its display name (Trend channel, Monte Carlo (GBM), Record high, Technical). The **Weight** field holds the stored relative weight (0 to 1000, no unit; 0 leaves a model out). The columns **In the targets** and **In the score** show the model's Target share and Score share as the API worked them out for the saved weights, in muted text; they do not change while you type, and Monte Carlo is always 0% in the score. The **Total** row shows `weight_share_total`, summed before rounding, so it reads 100% even when the four rounded shares add to 99,99%. The weights are never rescaled to percentages: what you type is what is stored.
  - **The Monte Carlo weight is saved as entered.** It is an ordinary editable field now; earlier versions showed a disabled 0 and saved 0 whatever was stored. A weight above 0 only affects the targets, never the score.
  - With Default model, the weights table is hidden and a **Model** list lets you pick Trend channel, Monte Carlo (GBM), Record high or Technical.
- **Label thresholds**: **Underpriced below** (between -100 and 0) and **Overpriced above** (between 0 and 100). A three-band gauge beside the fields (Underpriced, On price, Overpriced, scale -100 to +100) is sized by the thresholds you type; while a typed value is invalid the gauge keeps the stored ones. The fields accept a leading + or the minus sign (+33, −33).
- **Suggested analysis period**: a fixed table with one row per **Sell window** step and a **Suggested period** select (6M, 1Y, 3Y, 5Y, 10Y or MAX). The rows read "Up to 1 month", "Up to 6 months", "Up to 2 years" and "Longer than 2 years", written by the API (`period_rule_labels`); raw day counts are never shown. Steps cannot be added or removed on the screen; change the bounds through the API.
- **Model parameters**: one card per model (Trend channel, Monte Carlo (GBM), Record high, Technical) with its parameters, a help line each, and the **Minimum data points** for that model: Band width k, Monte Carlo paths, Bollinger length (days), Bollinger width (σ), RSI length and Moving average (days).

Numbers follow the [number input rule](app-shell.md#number-input-in-settings): a decimal comma (2,5), with dots as thousands separators. Text that is not a number shows "Enter a number, like 1,5." under the field. When the API refuses a value, its message appears under that field and replaces the field's help line; a rule that spans several fields appears in the alert above the buttons with a label, "Weights: …", "Thresholds: …" or "Suggested period: …"; an error that names no field at all appears there as a plain message. A field's error clears as soon as you edit that field. Nothing is stored when a check fails. After a successful save or reset a "Settings saved" toast appears at the bottom right with "Valuation settings are in effect." and a **Close** button.

What a save changes:

- Target source, weights, thresholds and the suggested-period rule apply at once to the projections you see, with no recompute.
- Model parameters and minimum data points make the affected models recompute on the next projection.

The Symbol page refreshes its numbers and suggested period after a save, and so does the Dashboard Valuation labels tile. The gauge ticks and the label both follow the thresholds you save.

### `GET /api/v1/valuation/settings/defaults`

Returns the defaults the reset restores, in the same shape as the settings document, at `settings_version` 0. Stores nothing. Needs a session (401 without one).

### `POST /api/v1/valuation/settings/reset`

Replaces the whole stored document with the defaults and returns it. It raises `settings_version` by one and publishes `ValuationSettingsChanged` like any save. When the stored settings already equal the defaults nothing changes: same version, no event. Needs a session (401 without one). The Settings screen offers it as **Reset to defaults**.

### `GET /api/v1/valuation/settings`

Returns the whole document and `settings_version`. Before the first save it returns the defaults at version 0. Needs a session (401 without one). Send back the `settings_version` you read when you save.

Fields:

- `weight_shares`: derived from `weights`, per model `{ "targets", "score" }` as fractions 0 to 1 (4 decimals). `targets` is the weight over the sum of all four weights; `score` is the weight over the sum of the three non-Monte-Carlo weights, so Monte Carlo's score share is always 0. Read-only: send only `weights` on a PUT.
- `weight_share_total`: the Weight share total, `{ "targets", "score" }`: the four shares summed before rounding (1 whenever a weight is above 0, so the totals row reads 100% although rounded shares may add to 99,99%). Read-only.
- `period_rule_labels`: the Period step labels, `{ "steps", "longer" }`: one string per step of `period_rule` in order ("Up to 1 month", "Up to 6 months", "Up to 2 years": whole years, else whole months, else days) and `longer` ("Longer than 2 years"; "Any window" with no steps). Read-only; the screen shows them instead of day counts.
- `default_model`: the model that drives the label, or `null` for the Consensus.
- `weights`: `trend_channel`, `monte_carlo`, `record_high`, `technical`, each 0 to 1000 (0 leaves a model out). At least one weight other than Monte Carlo must be above 0.
- `thresholds`: `lower` and `upper`. Scores above `upper` are overpriced, below `lower` underpriced. `lower` must be between -100 and 0 and `upper` between 0 and 100.
- `parameters`: `trend_channel_k` (above 0), `monte_carlo_paths` (1,000 to 50,000) and `technical` (`bollinger_length`, `bollinger_width`, `rsi_length`, `moving_average_length`; lengths at least 2).
- `period_rule`: `steps` (each `max_days` and `period`, in strictly increasing `max_days`) and `longer` for longer windows.
- `min_points`: closes each model needs before it carries a too-few-data warning. Each value must be at least the model's floor: 3 for trend channel and Monte Carlo, 2 for record high, and for technical the moving average length (its score floor, 200 by default).

### `PUT /api/v1/valuation/settings`

Replaces the whole document: send every field, there are no partial updates. It returns the stored document.

- `settings_version` is optional. When you send it and it is not the stored version (someone saved in between), the API answers 409 and stores nothing; read the document again and retry. Left out, the check is skipped, but the store still refuses two concurrent saves of the same version.

- An invalid document returns a 422 problem (`application/problem+json`) naming the reason, for example only Monte Carlo weighted, a weight above 1000, or fewer Monte Carlo paths than 1,000 or more than 50,000. A whole-document check points at one of these (the settings screen shows them with a readable label, see Settings): `weights`, `min_points.<model>`, `thresholds` or `period_rule`. Nothing is stored.
- A PUT that changes nothing keeps the version and publishes no event.
- A PUT that changes something raises `settings_version` by one and publishes `ValuationSettingsChanged` (version and changed section names) in the same transaction. Section names: `target_source`, `weights`, `thresholds`, `parameters`, `period_rule`, `min_points`.
- 401 without a session.
- The Monte Carlo weight is stored exactly as sent (any 0 to 1000); the API never turns it into 0, and since task 14-09 neither does the settings screen.

## Label board

The label board stores each added Symbol's current label and score for the 1-month window, at the period suggested for it. It is refreshed when new prices arrive (also for Symbols priced before the board existed) and the labels are recalculated after any Valuation settings change. A price update only refreshes the board; the daily recalculation and a settings change also announce label changes (see [Label change alert](notifications.md#label-change-alert)).

### `GET /api/v1/valuation/labels`

Lists the board, one item per added Symbol that has a label. Needs a session (401 without one).

- Items: `symbol_id`, `name`, `label` (overpriced, on price or underpriced), `score` (-100 to 100), `period` (the analysis period used) and `last_price_date`.
- Only added Symbols appear; a removed Symbol disappears.
- A Symbol with too little data for a score, or without prices, has no item. Do not expect one row per added Symbol.
- Cursor pagination: `cursor` and `limit` (default and maximum 100), with `next_cursor`. A bad cursor or a limit outside 1 to 100 returns 422.
- The Dashboard shows the board in its **Valuation labels** tile (name linked to the Symbol, label badge with score; up to 100 rows). See [App shell](app-shell.md#dashboard).

### Published interface for other modules

Other modules (Withdrawal, the daily recalculation, the Dashboard) use the `ValuationApi` in `app.valuation.application.api`:

- `window_valuations(symbol_ids, window)`: score, label, targets (Money, 4 dp, in the Symbol's currency), period, last price date, window end and notices per Symbol, plus the stored thresholds. One batch call and one price query; a Symbol without prices is absent. It does not use the projection cache and gives the same numbers as the Symbol page.
- `current_labels()`: the board, as above.
- `simulate_gbm(request)`: seeded monthly GBM paths from the given daily values' drift and volatility. It keeps its own limit of 100,000 paths; the 50,000 cap applies to the settings and the live projection only.
