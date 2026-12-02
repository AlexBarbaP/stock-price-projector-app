# Valuation

The projection endpoint is read-only: it projects a Symbol's price to the end of a sell window and stores nothing but its cache. The settings endpoints read and replace the stored Valuation settings. Every call needs a logged-in session. The Symbol page shows the same numbers on screen (see [On the Symbol page](#on-the-symbol-page)).

## Projection

`GET /api/v1/valuation/symbols/{id}/projection`

It runs the four models on the Symbol's stored closes and returns, for the chosen analysis period and sell window:

- One entry per model (trend channel, Monte Carlo, record high, technical) with its Target prices (low, fair, high), its Valuation score and any warning. All four models are built.
- The Consensus: the weighted average of the models that have a value, and which models it used.
- The Target source: what the suggested targets and score come from, by default the Consensus. If the Default model has no value, the answer falls back and carries notices saying so.
- `accuracy`, on each model and on the Target source: how the targets fared on past dates in the analysis period, for the same sell window (see below).
- `target_source` also carries `high_vs_last_close` (the High target against the last close as a ratio, `high / last close - 1`, 4 decimals, so 0.0660 is +6,60%; null without targets) and `summary`, one sentence on where the targets and score come from. The first case that applies wins: every weight is 0; a weighted model gives no targets for the window (the others are re-weighted); weighted models have too few data points in the analysis period (the sentence gives the count of such models; a custom period is named by its dates in the app's date style, nl-NL short months, for example "2 mrt 2015 to 30 nov 2020"); otherwise the weighting (equal weights, also when the non-zero weights differ by at most 0.01 (a rounded split such as 33,34/33,33/33,33), or your weights, Monte Carlo not in the score, models left out by weight 0). With a Default model it names the model, or says why the answer fell back to the Consensus (no value, or no score). The wording can change as the screens do; show it as written. "Consensus of N models" still counts the models that had a value.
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

Each model entry and the target source carry an `accuracy` object with `status` and `min_samples` (the required number of dates as applied when scoring, 20 by default, always present; entries cached before this field existed read 20):

- `measured`: `hit_rate` (share of past dates on which the price reached the high target within the window, 0 to 1), `median_error` (signed: negative means the fair target was too high, positive too low) and `median_abs_error`, all ratios rounded to 4 decimal places, and `samples` (the number of dates scored).
- `not_enough_history`: fewer than the required number of past dates could be scored; `samples` says how many and `min_samples` how many are required (20), so a screen can say "13 of 20". The rates are empty.
- `not_applicable`: the model gives no targets for this window, with a `reason`. The technical model gives none for windows over 3 months, so it always reads not applicable there.

The target source's accuracy is that of the Default model when it gives its own targets, and otherwise that of the Consensus. It is computed on every request; the models' accuracy is cached with their results.

### Caching

After each daily price update (and each settings change) the app precomputes every sell window preset at the suggested period for every Symbol, so the first Symbol page load afterwards is served from the cache and is fast. Saving settings recomputes them all, which can take a while with many Symbols or high Monte Carlo path counts. Cached results of a Symbol with an older last price date are deleted. Projections are cached per model. A model is recomputed when the last price date, that model's parameters or its minimum points change. Weights, thresholds, target source, period rule and data age apply instantly, with no recompute. The target source's accuracy is the exception: it is recomputed on every request (when the Consensus is the source, its backtests cost tens of milliseconds on any analysis period of a 30-year series; a full projection stays under 1 s, almost all of it the live Monte Carlo), because the weights are not in the cache key.

## Suggested period

`GET /api/v1/valuation/suggested-period?window=&window_unit=` returns `{ "period": "3Y" }`, the analysis period the Period suggestion rule gives for the window. By default up to 1 month gives 1Y, up to 6 months 3Y, up to 2 years 5Y, longer gives Max. An invalid window is a 422.

## On the Symbol page

Open a Symbol from the Symbols list. The valuation sits under the Symbol header, in this order: the inputs card (with its alerts), the "Valuation score" card beside the "Suggested limit sell price" card, the "Price and targets" chart and the "Model comparison" card. Every figure comes from the projection endpoint above; the screen computes nothing itself. All four models (trend channel, Monte Carlo, record high and technical) have values today. Prices keep up to 4 decimals.

### Inputs

- **Sell within**: type a whole number and pick weeks, months or years. The default is **3 months**. The window runs from 1 week to 5 years (the number is from 1 to 260). Next to it the card shows when the window **ends** ("ends 28 feb 2027") and the line "Counted from today. Targets apply to the end date."
- **Analysis period**: presets 6M, 1Y, 3Y, 5Y, 10Y and Max, and Custom. The suggested period carries a small blue dot, and a line under the buttons says "Suggested for a 3-month window: 1Y". Until you pick one yourself, the suggested period applies and is selected. When you pick another one, the line adds "You chose 5Y." and a **Use 1Y** button that goes back to the suggestion. Changing the window drops your choice and goes back to the suggestion.
- **Custom** opens From and To dates; press Apply. Both dates are needed, and From must not be after To: otherwise the screen shows "From must be on or before To." and **Apply** is disabled. If the period ends after the last price date or holds no closes, the screen shows the error from the API. With a Custom period that ends before the last price date, the score still compares today's price (the last close) with the trend, and the bands start at today's price.

#### Alerts in the inputs card

- **Too few data** (amber): "Only 120 daily closes in the 1Y period: too few for Trend channel" (or "two models", "three models"). The body says what each model needs ("Trend channel and Record high need 250, Technical needs 200"), whether the targets are still shown ("Its targets are shown but may be unstable.") or may be missing, and, when you chose a period other than the suggested one, "Choose 1Y or longer for a reliable result." with a **Use 1Y** button (the suggested period).
- **Fallback** (blue): "Default model gives no value for this window; showing the consensus instead." (or "gives no score ... the consensus score instead"). The body names your default model and the reason, says whether targets, score or both come from the consensus of the other models, and links to the Valuation settings.

#### Recalculating

While new numbers load, the previous ones are not shown as if current: the inputs card says "Updating targets, score and accuracy for 5Y…", the alerts above are hidden, and the score card, the limit card, the chart and the comparison card turn into grey skeleton blocks shaped like their content (the advice notice under the limit card stays). The first load shows the same skeletons.

### Score and limit cards

- **Valuation score** (left, 5 of 12 columns): a gauge from -100 (cheap) to +100 (expensive) with the label badge (Overpriced, On price or Underpriced, filled in the label's colour; the text always names the label) and the score (a minus sign for negative values). The two ticks mark your stored Label thresholds and the numbers under the gauge show them. With no score it reads "No label" and "No score for this window.". The footer sentence names the target source and the high-target rule: "Score of the target source (Consensus). Above 50 is overpriced: the price is high compared with its own history, a good moment to sell." (the number is your upper threshold).
- **Suggested limit sell price** (right, 7 of 12 columns): the High target, with "by" the end of the sell window, a ratio sentence for how far it sits from the last close ("+6,60% above the last close of € 98,31 (21 nov)", "1,20% below ..."), then Fair ("expected price") and Low. The ⓘ explains that a limit sell order at this price fills if the price reaches the high before the window ends. If the targets have no value you see "No targets for this window". The source line reads "Default model: <name>" or "Consensus of N models", and "(fallback from <model>)" after a fallback.

### Price and targets chart

One chart replaces the old price chart: the price history of the analysis period, then from "Today" (a marker at the last price date) projected bands to the end of the window: a shaded low-to-high range and a dashed fair line per model. The Target source band is drawn in the foreground colour. The price axis shows prices with 2 to 4 decimals and Dutch grouping, the time axis shows month names, and the chart uses the shared chart look.

- **Legend**: a Price entry and one toggle button per model, each with its colour; press one to hide or show its band (it also leaves the table). A model with no targets is disabled and says "no targets". The last chip is the Target source, tagged "target".
- **Sell window**: the part of the chart from today to the window end is shaded.
- **End labels**: at the right edge each band is labelled Low, Fair and High with its price; the chart keeps room for them.
- **Zoom**: the slider under the chart spans the analysis period, and scrolling over the chart zooms too. The first view keeps at least the last three months of history.
- **Chart or table**: the **Chart** / **Show as table** switch swaps the chart for two tables: the targets per model (Low, Fair, High) and the closes of the period, newest first, with **Show more** for older ones.
- The caption under the chart explains the shading and the dashed line and gives the end date.

### Model comparison

One row per model with Low, Fair, High, a Range vs last close bar and the Score, and a final highlighted row for the Target source (tagged "target", with the API's one-sentence summary under its name). The card's description names the end date, the window and the analysis period.

- **Score cell**: the label badge with the score (for example "Overpriced 62"). Each model has its own label and score, not only the Target source.
- **"—" with the reason**: a model with no value shows "—" in every number cell and, under its name, the reason ("have 4, need 250"), plus "· your default model" when it is your Default model.
- **Too few data**: an amber badge under the model name, "Too few data: 120 of 250 closes needed". The row still shows targets if the model gave them.
- **Targets only**: Monte Carlo shows "—" for its score with "adds targets only" under it; it gives targets to the Consensus but never a score. Under its name, "Chance to touch the high within 3 months: 18%" is the share of simulated paths that reach the High target after today. Low, fair and high are the 10th, 50th and 90th percentiles of many simulated prices at the window end. The same inputs always give the same numbers.
- The technical model shows no targets for windows over 3 months and says so.

#### Accuracy columns

After Score the table has three columns, **Hit rate**, **Median error** and **Samples**, on every model row and on the final row for the Target source. They show how well the model would have done on the Symbol's own past for the chosen window length. The figures come from the API; the screen computes nothing.

- **Hit rate**: the share of past dates where the high target was reached within a window of the same length, as a Dutch percentage, for example "67%".
- **Median error**: the typical signed distance between the fair target and the actual price at the window end, with a true minus sign, for example "−2,8%".
- **Samples**: how many past dates the two figures rest on.
- **Not enough history**: fewer than 20 samples is too few to trust. Hit rate reads "Not enough history", median error "—", and Samples shows "have of need", for example **13 of 20**.
- **n/a**: the model has no accuracy for this window (the technical model for windows over 3 months). Hit rate and median error read "n/a" and Samples "—".
- The **ⓘ** next to "Hit rate" explains both measures; it opens by hover, keyboard focus or tap (Escape closes it).
- The values refresh when you change the sell window or the analysis period.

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
  - With Consensus, a **weights table** lists the four models, each with a colour swatch and its display name (Trend channel, Monte Carlo (GBM), Record high, Technical). The **Weight** field is a percentage with a "%" beside it (0 to 100, up to 2 decimals; 0 leaves a model out). The four weights must total 100%. A **Total** row under the table adds what you type; while the total is not 100 it shows "Weights must total 100%" and **Save valuation settings** is disabled. The columns **In the targets** and **In the score** show the model's Target share and Score share as the API worked them out for the saved weights, in muted text; they do not change while you type, and Monte Carlo is always 0% in the score. Before you edit, the Total row shows the saved `weight_total`. While a weight is being edited the table says "Applies when you save." (the shares above are still the saved ones). Model names in the table, parameters and minimums come from the API (`model_names` on the settings response), not from the screen. **Reset to defaults** gives 25% to each model. Weights are never rescaled: what you type is what is stored. On upgrade your existing weights were converted once to percentages in proportion (each weight over the sum, times 100, rounded to 2 decimals, any remainder added to the largest), so the shares and the Consensus are unchanged within rounding.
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

- `model_names`: the display name of each model (`trend_channel`, `monte_carlo`, `record_high`, `technical`), read-only; the settings screen labels weights, parameters and minimums with it.
- `weight_shares`: derived from `weights`, per model `{ "targets", "score" }` as fractions 0 to 1 (4 decimals). `targets` is the weight over the sum of all four weights; `score` is the weight over the sum of the three non-Monte-Carlo weights, so Monte Carlo's score share is always 0. Read-only: send only `weights` on a PUT.
- `weight_share_total`: the Weight share total, `{ "targets", "score" }`: the four shares summed before rounding (1 whenever a weight is above 0, so the totals row reads 100% although rounded shares may add to 99,99%). Read-only.
- `period_rule_labels`: the Period step labels, `{ "steps", "longer" }`: one string per step of `period_rule` in order ("Up to 1 month", "Up to 6 months", "Up to 2 years": whole years, else whole months, else days) and `longer` ("Longer than 2 years"; "Any window" with no steps). Read-only; the screen shows them instead of day counts.
- `default_model`: the model that drives the label, or `null` for the Consensus.
- `weights`: `trend_channel`, `monte_carlo`, `record_high`, `technical`, percentages as decimal strings (for example `"25.00"`), each 0 to 100 with at most 2 decimals (0 leaves a model out). The four must total exactly 100 and at least one weight other than Monte Carlo must be above 0. The response also carries `weight_total` (the sum, read-only).
- `thresholds`: `lower` and `upper`. Scores above `upper` are overpriced, below `lower` underpriced. `lower` must be between -100 and 0 and `upper` between 0 and 100.
- `parameters`: `trend_channel_k` (above 0), `monte_carlo_paths` (1,000 to 50,000) and `technical` (`bollinger_length`, `bollinger_width`, `rsi_length`, `moving_average_length`; lengths at least 2).
- `period_rule`: `steps` (each `max_days` and `period`, in strictly increasing `max_days`) and `longer` for longer windows.
- `min_points`: closes each model needs before it carries a too-few-data warning. Each value must be at least the model's floor: 3 for trend channel and Monte Carlo, 2 for record high, and for technical the moving average length (its score floor, 200 by default).

### `PUT /api/v1/valuation/settings`

Replaces the whole document: send every field, there are no partial updates. It returns the stored document.

- `settings_version` is optional. When you send it and it is not the stored version (someone saved in between), the API answers 409 and stores nothing; read the document again and retry. Left out, the check is skipped, but the store still refuses two concurrent saves of the same version.

- An invalid document returns a 422 problem (`application/problem+json`) naming the reason, for example weights that do not total 100 (the problem names the total, at `body.weights`), only Monte Carlo weighted, a weight above 100, or fewer Monte Carlo paths than 1,000 or more than 50,000. A whole-document check points at one of these (the settings screen shows them with a readable label, see Settings): `weights`, `min_points.<model>`, `thresholds` or `period_rule`. Nothing is stored.
- A PUT that changes nothing keeps the version and publishes no event.
- A PUT that changes something raises `settings_version` by one and publishes `ValuationSettingsChanged` (version and changed section names) in the same transaction. Section names: `target_source`, `weights`, `thresholds`, `parameters`, `period_rule`, `min_points`.
- 401 without a session.
- The Monte Carlo weight is stored exactly as sent (any 0 to 100, within the total of 100); the API never turns it into 0, and since task 14-09 neither does the settings screen.

## Label board

The label board stores each added Symbol's current label and score for the 1-month window, at the period suggested for it. It is refreshed when new prices arrive (also for Symbols priced before the board existed) and the labels are recalculated after any Valuation settings change. A price update only refreshes the board; the daily recalculation and a settings change also announce label changes (see [Label change alert](notifications.md#label-change-alert)).

### `GET /api/v1/valuation/labels`

Lists the board, one item per added Symbol that has a label. Needs a session (401 without one).

- Items: `symbol_id`, `name`, `label` (overpriced, on price or underpriced), `score` (-100 to 100), `period` (the analysis period used) and `last_price_date`.
- The response also summarises the whole board, not just the page: `oldest_last_price_date` (the oldest close any label rests on; null for an empty board) and `shared_period` (the analysis period every label uses; null when they differ). The Dashboard tile reads both from here.
- Only added Symbols appear; a removed Symbol disappears.
- A Symbol with too little data for a score, or without prices, has no item. Do not expect one row per added Symbol.
- Cursor pagination: `cursor` and `limit` (default and maximum 100), with `next_cursor`. A bad cursor or a limit outside 1 to 100 returns 422.
- The Dashboard shows the board in its **Valuation labels** tile (name linked to the Symbol, label badge with score; up to 100 rows). See [App shell](app-shell.md#dashboard).

### Published interface for other modules

Other modules (Withdrawal, the daily recalculation, the Dashboard) use the `ValuationApi` in `app.valuation.application.api`:

- `window_valuations(symbol_ids, window)`: score, label, targets (Money, 4 dp, in the Symbol's currency), period, last price date, window end and notices per Symbol, plus the stored thresholds. One batch call and one price query; a Symbol without prices is absent. It does not use the projection cache and gives the same numbers as the Symbol page.
- `current_labels()`: the board, as above.
- `simulate_gbm(request)`: seeded monthly GBM paths from the given daily values' drift and volatility. It keeps its own limit of 100,000 paths; the 50,000 cap applies to the settings and the live projection only.
