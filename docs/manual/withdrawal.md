# Withdrawal

The withdrawal inputs are your Yearly target for each calendar year and the multipliers that scale a month's amount by the portfolio label. Set them in Settings, under Withdrawal (see [Withdrawal settings](#withdrawal-settings)), or through the API. The plan itself is on the [Withdrawal plan screen](#the-withdrawal-plan-screen). Every API call needs a logged-in session; without one the answer is 401.

## The Withdrawal plan screen

Open **Withdrawal plan** in the menu (address `/withdrawal-plan`). The screen shows the current year's latest plan. Every figure comes from the API; the screen works nothing out itself. While the plan loads it says "Loading plan…"; if it cannot be loaded it shows "Could not load the plan."

The [Dashboard](app-shell.md#dashboard) also has two tiles for the plan, **Yearly progress** and **This month's plan**, with the same figures and the same **Record sale of <ETF name>** button.

### No target yet

When the year has no target, the screen shows "Set a yearly withdrawal target to get a plan." and a link, **Set a target in Settings**, that opens Settings on the Withdrawal section (see [Withdrawal settings](#withdrawal-settings)).

### Progress

- A line "Withdrawn € X of € Y (year)": what you have withdrawn so far and the yearly target. The Dashboard tile has the same wording without the year.
- A progress bar, "Progress towards the yearly target": withdrawn divided by target, never more than full. It is hidden when the target is 0.
- **Projected year-end** and **Shortfall**, with the note "Soft target: a shortfall is spread over the remaining months, never forced."

### Month table

One row per month of the year, with the columns **Month**, **Portfolio label**, **Suggested amount** and **Sales**.

- The current month is highlighted (bold, grey background) and marked "This month".
- A past month shows the amount withdrawn in it and the word "Withdrawn".
- The current month and each future month show the portfolio label badge with its multiplier (for example "× 1,50", with a space after the sign and two decimals), the suggested amount, and the sales for that month.
- The current month also shows under its amount "Withdrawn X, still to sell Y".

### Suggested sales

Each sale line reads: the ETF's name, the whole number of shares, a limit price and the approximate amount, worded "N shares, limit P (≈ € A)", for example "10 shares, limit € 98,50 (≈ € 985,00)". The Dashboard tile uses the same wording. Sell at that price or better. When a Symbol closes at or above its limit price, a notification tells you; see [Limit price alert](notifications.md#limit-price-alert).

Each sale line has a **Record sale of <ETF name>** button (for example "Record sale of Fake Steady Fund"). See [Record a suggested sale](#record-a-suggested-sale).

An ETF left out of the plan appears as "Skipped: ..." with one of four reasons:

- underpriced
- no valuation
- no limit price
- no whole share left

### Record a suggested sale

Press **Record sale of <ETF name>** on a suggested sale. The same sheet as the Wallet's opens, locked to **sell** (the type cannot be changed) and prefilled with the ETF as the Symbol, the suggested whole shares, the limit price as the price, and today's date. Change any value you need, then press **Save**. The sale is recorded through `POST /api/v1/withdrawal/sales` (see [Record a sale](#record-a-sale)).

- When the plan was recalculated, a status line reads "Sale recorded. Plan updated." The plan, Progress and Plan history refresh, and the sell shows in the Wallet.
- When the sale is recorded but the plan could not be recalculated just now, it reads "Sale recorded. The plan will update shortly." The plan catches up on its own.
- If you sell more shares than you held on the date, the sheet stays open and says "You hold N shares on <date>; you can't sell M." Nothing is recorded.

### Nothing to sell this month

When no sale is suggested, the month shows **Nothing to sell this month** and one sentence:

| Reason | Sentence on screen |
| --- | --- |
| `no-valuation` | No valuation is available for the ETFs you hold yet. |
| `target-reached` | The yearly target is already reached (shown before `no-valuation`, so a reached target says so even with no valuation). |
| `portfolio-underpriced` | The portfolio is underpriced and its multiplier is exactly 0, so selling waits for a better price. |
| `scaled-to-zero` | The multiplier is exactly 0 for the portfolio label, so nothing is planned. |
| `month-covered` | Nothing is left to sell this month: sales recorded this month already cover its amount, or only a remainder that rounds to €0.00 is left. |
| `no-eligible-etf` | No ETF is eligible to sell this month. |
| `below-one-share` | The amount is less than one share of any eligible ETF. |

### Plan history

Under the table, **Plan history** lists the year's earlier plans, latest first: the date, why the plan was made (Sale recorded, Transactions changed, Target changed, Multipliers changed, Valuation settings changed, Daily update, or Plan calculated), the target, the projected year-end and the label with its multiplier. With none it says "No earlier plans this year." Press **Load more** to see older entries. If the history cannot be loaded it shows "Could not load the plan history."

Each entry shows what the plan changed against the year's previous one: the sale that triggered it (ETF, shares and price, for "Sale recorded"), the previous target, label and multiplier when they changed, the current month's limit prices and what is still to sell, whether the month's suggestion is unchanged, and the share changes (month by month, "was N" to N, 0 meaning no sale). The year's first plan has no previous values and no share changes. A sale that could not be stored with the plan (a price or share count that rounds to 0, or a plan stored first by the transaction update) shows no sale.

A **Daily update** entry is made by the daily price update, at most one per plan month and only when the plan changed. After a few days offline you get one entry per month covered, not one per day. The first one of a new month also raises a "New plan month" [notification](notifications.md#new-plan-month-alert).

### Advice notice

The screen ends with "Estimates based on historical prices, not investment advice."

## Withdrawal settings

Open **Settings** and choose **Withdrawal**. One card holds one form with one button, **Save withdrawal settings**; **Reset scaling to defaults** sits beside it. Numbers follow the [number input rule](app-shell.md#number-input-in-settings): comma for decimals, dots as thousands separators. While the settings load the card shows grey rows; if they cannot be loaded it shows "Could not load the Withdrawal settings."

### Yearly target

- The **Year** select offers this year and next year, from `GET /withdrawal/years`, by the Amsterdam date on the server (not your browser's clock).
- **Yearly target** has a € prefix and shows the saved target. When the year has no target yet but last year has one, the field is prefilled with last year's target and the help line says so; a prefilled value is only a suggestion until you save, and counts as a change when you do.
- The switch **Dividends count toward the target** says whether dividends received count as withdrawn.
- A negative amount shows "Enter € 0,00 or more."; text that is not an amount shows "Enter an amount, like 24.000,00." The error replaces the help line, nothing is saved, and it clears when you edit the field.

### Valuation scaling

- A table with one row per portfolio label (Overpriced, On price, Underpriced): a label badge, a **×** input with two decimals (decimal comma) and an **Effect** sentence written from the API's `effects`: "Sell 50% more than the base amount", "Sell 25% less than the base amount", "Sell the base amount", or "Never sell underpriced ETFs". The sentences describe the saved multipliers; while you edit a multiplier its row reads "Applies when you save.", and an invalid one shows no percentage.
- When the underpriced multiplier is stored as 0 its row is drawn fixed: the input is disabled and the effect reads "Never sell underpriced ETFs (fixed)". The form does not change it; to raise it, change it through the API (`PUT /withdrawal/settings`). Once it is above 0 the row is an ordinary editable row.
- The allowed range is 0 to 3, up to 2 decimals. Text that is not a number shows "Enter a number, like 1,5." under that field.
- **Reset scaling to defaults** restores 1,50, 0,75 and 0,00 and shows the "Settings saved" toast.

### After a save and on errors

- **Save withdrawal settings** sends only the part you changed: the target and dividends, the multipliers, or both. When everything succeeded a "Settings saved" toast appears at the bottom right with "Withdrawal settings are in effect." and a **Close** button.
- When only one part is saved, no toast appears. The alert reads "Not everything was saved" and names what was saved ("The yearly target was saved; the valuation scaling was not." or the other way round); the refused field keeps what you typed and its message. Fix it and save again.
- The plan recalculates shortly after a save (see [The plan](#the-plan)); the plan and its history refresh on their own.
- When the API refuses a value, its message appears under the field. A message that names no field appears in the alert above the buttons.

## Selectable years

`GET /api/v1/withdrawal/years` answers `{"current": 2026, "years": [2026, 2027]}`: this year by the owner's Amsterdam date and the Withdrawal years the Settings form offers (this year, then next year). Needs a session.

## Yearly target for a year

- `GET /api/v1/withdrawal/years/{year}` shows the year (2000 to 2100). A year with no target set still answers 200, with `target` null and `dividends_count` true.
- `PUT /api/v1/withdrawal/years/{year}` saves the target and answers with the same body as the GET. Send the whole body:

```json
{"target": "12000.00", "dividends_count": true}
```

| Field | Meaning | Allowed | Default |
| --- | --- | --- | --- |
| `target` | The amount in EUR you want to withdraw in the year. Soft: missing it is allowed. | 0 or more, up to 2 decimals | none until saved |
| `dividends_count` | Whether dividends received count as withdrawn. | true or false | true |

The answer also has `previous_target`, last year's target, null when last year has none. It is only for prefilling a form: a new year never copies it, and `previous_target` cannot be sent.

## Multipliers by portfolio label

- `GET /api/v1/withdrawal/settings` shows them, with `effects` (Scaling effect): per label `{ "kind", "percent" }`, where `kind` is `more` or `less` (by `percent`, a whole number: `abs(multiplier - 1) x 100`), `base` at exactly 1 (percent 0) or `never` at 0 (percent 100). The screen words them. Read-only: send only `scaling`. The PUT, the defaults and the reset answer with `effects` too.
- `PUT /api/v1/withdrawal/settings` replaces all three and answers with the saved values (and `effects`). The underpriced multiplier stays editable here even though the screen draws it fixed while it is 0:

```json
{"scaling": {"overpriced": "1.50", "on_price": "0.75", "underpriced": "0.00"}}
```

| Label | Default | Allowed |
| --- | --- | --- |
| `overpriced` | 1.50 | 0 to 3, up to 2 decimals |
| `on_price` | 0.75 | 0 to 3, up to 2 decimals |
| `underpriced` | 0.00 | 0 to 3, up to 2 decimals |

Values are always shown with two decimals, so what you save reads back the same.

## The plan

Saving a target or multipliers recalculates the plan shortly after the save (a moment later, not inside the save's answer). The plan is also computed the first time you ask for it in a new month. It also recalculates shortly after any transaction is recorded, edited, deleted or imported (for any year, since holdings count all years) and after the valuation settings change. When the plan's inputs are unchanged nothing is stored, so the history gets no duplicate entry.

- `GET /api/v1/withdrawal/plan` shows the current year's latest plan. `status` is `no-target` only while the year has no target (only `year` and `status` are set), otherwise `ok`.
- With `ok` the answer has: `summary` (`target`, `withdrawn_so_far`, `projected_year_end`, `shortfall`, all EUR, and `progress`: withdrawn divided by target, 0 to 1 with 4 decimals, capped at 1, null when the target is 0; progress is computed with the plan, in `CurrentPlan.progress`, not by the HTTP layer), `portfolio_score`, `portfolio_label` (null when no held ETF has a score and a value), `multiplier`, `plan_month`, `trigger` and `created_at` (why and when it was made), and 12 `months`.
- Each month has `kind`: `past` (only `withdrawn` matters), `current` or `future`. Current and future months have `amount`, `still_to_sell`, `planned_proceeds`, `sales` (whole `shares` at a `limit_price`, with the `amount`), `skipped` ETFs with a reason (`underpriced`, `no-valuation`, `no-limit-price`, `no-shares`) and, when no sale is suggested, `nothing_to_sell` with a reason: `no-valuation`, `target-reached`, `portfolio-underpriced`, `scaled-to-zero`, `month-covered`, `no-eligible-etf` or `below-one-share`.
- A month whose sales net below zero after fees counts as nothing withdrawn.
- Plan-level fields: `prices_as_of` (the oldest price date among the ETFs you hold when the plan was made; null when none has a price) and `prices_stale` (true when a trading day's close is missing since then; null without `prices_as_of`). A recalculation with unchanged inputs moves `prices_as_of` forward without adding a history entry.
- `summary` also has `still_planned` (planned proceeds of the current and later months), `planned_progress` and `projected_progress` (each 0 to 1, 4 decimals, capped at 1, null when the target is 0), `dividends_included` (the dividends counted in `withdrawn_so_far`; 0 when the dividends setting is off) and the past-months totals: `past_months` (how many months are past), `past_withdrawn_sales` and `past_withdrawn_dividends`. The totals and `dividends_included` are null for a plan stored before these fields existed.
- Each month also has `portfolio_label` and `multiplier` (a past month keeps the ones it had in the earlier plan, not today's), `base_amount` (the month's share before scaling), `still_to_withdraw_at_start` (the amount left at the start of the month), `months_left` (this month to December, December is 1), `carried_in` (what the previous month meant to take and left unsold; above 0 it is spread over the months left), `not_covered` (the part of the amount the suggested sales do not reach, usually because only whole shares are sold), `not_needed` (eligible ETFs with no sale because earlier ETFs cover the amount, each with `symbol_id`, `label` and `score`) and `recorded` (your sell transactions of that month: `transaction_id`, `symbol_id`, `trade_date`, `shares`, `fill_price`, `net_proceeds`). Recorded sales are read from your transactions each time, so an edit or delete shows at once. A past month also has `withdrawn_sales` and `withdrawn_dividends`. The amounts, base, months left and carried in are null on a past month.
- Each suggested sale has `label`, `score` and, when the share count differs from the previous plan of the year for the same ETF and month, `previous_shares` ("was N"). Null when unchanged or when the earlier plan had no sale for it.
- `GET /api/v1/withdrawal/settings/defaults` returns the default multipliers (overpriced 1.50, on price 0.75, underpriced 0.00). `POST /api/v1/withdrawal/settings/reset` restores them (the underpriced multiplier stays editable afterwards) and returns the settings; the plan recalculates shortly after, and nothing changes when the settings are already the defaults.
- `GET /api/v1/withdrawal/plan/history` lists a year's earlier plans, latest first, with `cursor`, `limit` and `year` (default: the current year; a year outside 2000 to 2100, an invalid cursor or an invalid limit is 422). Each item has `snapshot_id`, `created_at`, `trigger` (`sale-recorded`, `transactions-changed`, `target-changed`, `scaling-changed`, `valuation-settings-changed`, `first-view`), `plan_month`, `target`, `withdrawn_so_far`, `projected_year_end`, `portfolio_label` and `multiplier`. A new entry appears only when something that affects the plan changed. Pass `?year=` to read an earlier year. Each item also has `detail`: `sale` (`symbol_id`, `shares`, `price`; null unless a `sale-recorded` plan stored since spec 14 has it), `previous_target`, `previous_portfolio_label`, `previous_multiplier` (null for the year's first plan), `limit_prices`, `still_to_sell`, `share_changes` (`month`, `symbol_id`, `previous_shares`, `shares`) and `suggestion_unchanged`.
- `GET /api/v1/withdrawal/plan/history/{snapshot_id}` returns one plan of any year as it was made: the fields of `GET /plan` plus `detail`. `recorded` is empty and `prices_stale` is null for it. An unknown id is 404, an id that is not a UUID is 422.

## Record a sale

`POST /api/v1/withdrawal/sales` records a sell in your portfolio and answers with the updated plan.

```json
{"symbol_id": "<Symbol ID>", "trade_date": "2026-11-20", "quantity": "10", "price": "98.50", "fees": "1.50"}
```

| Field | Meaning | Allowed |
| --- | --- | --- |
| `symbol_id` | The tracked ETF sold | a tracked Symbol |
| `trade_date` | The day of the sale | a date |
| `quantity` | Shares sold | above 0 |
| `price` | Price per share in EUR | above 0 |
| `fees` | Fees in EUR | 0 or more, default 0 |

- The answer is 201 with the same body as `GET /api/v1/withdrawal/plan`, plus `plan_pending`.
- The sale counts as withdrawn at its net proceeds: amount minus fees.
- `plan_pending` is true when the sale is recorded but the plan could not be recalculated just now. The body then holds the latest stored plan. A year with a target and no stored plan answers `status` `ok` with no snapshot and empty `months`; `no-target` is answered only when the year has no target. The plan catches up shortly and the sale is never lost. Once the sale is recorded, nothing after it turns into a 5xx, except a lost database connection when the request commits.

Refusals record nothing:

- A sale of more shares than you held on `trade_date`: 422, type `negative-holding`, with `held`, `requested` and `trade_date`, as the portfolio reports it.
- A Symbol that is not tracked, or an invalid value (a quantity or price of 0 or less, negative fees, an unknown field): 422 with the offending field named.
- The ledger changed while the sale was being recorded: 409; send it again.
- No session: 401.

## Baseline comparison

The baseline asks: had you sold the same euros in equal monthly parts, each at the first trading-day close of the month, how would that compare with what you did? `GET /api/v1/withdrawal/baseline` answers it, one item per year that has sales, latest year first.

- Paging: `cursor` and `limit` (default page size, at most the maximum page size). The cursor is a year: the next page holds strictly earlier years. A bad cursor or a `limit` outside 1 to the maximum is 422. No session: 401. A year with no sales has no item, and so does a sale dated after today.
- Each year has `year`, `first_month` (the first month with a non-zero sale), `last_month` (December, or the current month for the current year), `symbols` and `totals`.
- Per symbol (one entry per Symbol sold that year): `symbol_id`, `status`, `shares_sold`, `actual_average_price` and `actual_proceeds` (sells at their gross amount: quantity times price, fees left out), `baseline_average_price`, `baseline_proceeds`, `difference` (actual minus baseline; positive when your timing beat the baseline) and `difference_percent` (the difference as a percentage of the baseline proceeds). `baseline_months` lists each month's `month`, `close` and `amount`.
- `status` is `compared`, or `no-closes` for a symbol with no close at all in the range. That symbol is shown with its actual proceeds, its baseline figures are null, and it is left out of the totals.
- `missing_months` lists months in the range without a close, each with a `reason`: `not-yet` (the current month, before its first trading day) or `no-close` (a past month the stored prices do not cover).
- `totals` sum the compared symbols only: `compared_symbol_ids`, `actual_proceeds`, `baseline_proceeds`, `difference` and `difference_percent`. A year with sales but no symbol with a close in the range has `status` `no-comparison` (otherwise `compared`) and null totals, not 0.
- Rounding: money 2 decimals, prices 4, shares 6, percent 2.
- A €0.00 sale is left out: it does not start the year's range, its quantity is not counted, and a year with only €0.00 sales has no item.
- The baseline sells at each month's first trading-day close, taken from the Quoted closes (the price as quoted that day, never adjusted afterwards). A month with no Quoted close is a missing month (`missing_months`); the adjusted close never stands in for it.
- A symbol whose Quoted closes exist but are not in EUR makes the request fail with 422 and problem type `currency-not-supported`. The body names the ticker and its currency ("<ticker> is quoted in <currency>; the app handles EUR only.") and carries `symbol_id` and `currency`. It is a clear refusal, not a server error. A symbol with no closes at all is not refused; it is `no-closes`.

Because the closes are the ones quoted at the time, a later split or distribution no longer changes a past year's baseline. Quoted closes that are still missing (days stored before the Quoted close was added and not yet filled, see the symbols page) show as missing months until they are filled.

### Baseline comparison panel

The Withdrawal plan screen shows the comparison under the plan, as a "Baseline comparison" panel. It appears whether or not a yearly target is set, because the baseline compares your recorded sales and does not use the target. All figures come from the API; the screen calculates nothing.

- A chart at the top shows, per year, your total proceeds next to the baseline proceeds. Its amount axis shows whole euros with Dutch grouping ("€ 12.000"). "Show as table" swaps it for a table of the same totals; "Show as chart" swaps back.
- Below it, each year has its own table, with a visible caption "Baseline <year>", and one row per ETF: actual and baseline average price, actual and baseline proceeds, the difference in euros and in percent, and a Total row. A positive difference means your timing beat the baseline. A value that does not exist is shown as an em dash.
- The current year is partial: its heading reads for example "Mar to Nov 2026 (so far)", and only the months up to now count.
- A month without a first-trading-day close is flagged under the year's table, naming the ETF and the month: "not yet" for the current month before its first trading day, or "no close" for a past month the stored prices do not cover.
- An ETF with no close at all in the range shows its actual figures and dashes for the baseline, and is left out of the Total row.
- Under the table, when an ETF has no closes, the note "Totals cover compared ETFs only; an ETF without closes is left out." appears.
- With no sales at all the panel says "No sales yet, so there is nothing to compare." If earlier years have sales but the current year has none, a line "<year>: no sales yet, so there is nothing to compare." appears above the earlier years.
- If the baseline cannot be loaded, the panel shows the problem's message (for a Symbol quoted in another currency: "<Symbol> is quoted in <CUR>; the app handles EUR only."), or "Could not load the baseline comparison." when there is none.
- The panel loads the latest years first; "Earlier years" loads the next page.
- Recording a sale on this screen refreshes the panel together with the plan and history.
- The advice notice sits at the bottom: the comparison is information, not advice.

## Longevity

How long your current holdings can pay a yearly target, as equal monthly withdrawals. It is a projection from past price history, not a promise.

`GET /api/v1/withdrawal/longevity` answers at the current year's saved target. Add `?target=` (EUR, 0 or more, at most 2 decimals) to ask a what-if: that target is used for this answer only and is never stored. A negative target or one with more than 2 decimals is 422 with the field named; no session is 401.

- `status` is `ok`, `no-target` (no target passed and the current Amsterdam year has none saved) or `no-history` (you hold something, but the held ETFs share fewer than 3 days of closes). All three are 200; with the last two there is no `median` or `pessimistic`.
- With `ok`, `median` and `pessimistic` (the 10th percentile) each give `years` (1 decimal), `months` and `beyond_horizon`. When the holdings still pay at the end of the 600-month horizon, `beyond_horizon` is true and `years` is 50.0: show it as "50+". With no holdings both cases are 0 years.
- The answer also has `target`, `what_if`, `paths` (10,000), `horizon_months` (600), `pessimistic_percentile`, `history_start`, `last_price_date`, `drift_annual` and `volatility_annual` (the last four are empty with no holdings).
- `median` and `pessimistic` also give `until_year`, the End year: the calendar year the money runs out in, counted from the current month ("until about 2045"); for a lifetime beyond the horizon it is the year the horizon ends, shown with `beyond_horizon`.
- `percentiles` lists, per calendar year from the current one, the 10th, 50th and 90th percentile (`p10`, `p50`, `p90`, EUR, 2 decimals, at most EUR 10^15) of the projected value after that many years of withdrawals; the current year is today's value. Empty without a projection.
- Assumptions: `holdings_value` (the start value, 0 with no holdings), `monthly_withdrawal` (target / 12), `seeded` (true: same inputs, same answer) and `inflation_adjusted` (false: the withdrawals are not adjusted for inflation); the first two are null without a projection.
- The withdrawal is the target divided by 12, rounded to the cent. The projection starts from the last value of your holdings' combined daily series (current shares times the last stored close of each ETF, over the days all held ETFs have a close). If a held ETF lacks the latest close, the start value lags by those days; `last_price_date` shows the as-of date.
- The same holdings, target and last price date always give the same answer. Results are kept in memory, per app, keyed on holdings, target, paths, horizon and the price-history stamp (first day, last day and row count of each held ETF's closes), so a repeat is instant. A change in holdings or target, a new close or a backfill computes a new answer. A corrected close on a day already stored does not change the stamp, so the old answer can stay cached until the app restarts; this is accepted. The cache is cleared when the app restarts.

`GET /api/v1/withdrawal/lifetime-snapshots` lists the saved Lifetime snapshots: one per year, latest year first, with `cursor` and `limit` (an invalid cursor or limit is 422). Each item has `year`, `target`, `median`, `pessimistic` (as above), `horizon_months` and `computed_at`. A snapshot is made at the year's saved target each time the plan recalculates and replaces that year's earlier one; only the current year's snapshot is refreshed (the projection runs on today's holdings), so earlier years keep what they had. Nothing is stored for a year with no target or when there is not enough price history, and a what-if never creates one.

### Longevity panel

The Withdrawal plan screen shows a "Portfolio longevity" panel under the Baseline comparison. All figures come from the API; the screen calculates nothing.

- The result sentence reads, for example, "At €30.000,00 a year, the portfolio is projected to last about 31,4 years (median), 18,2 years (pessimistic, 10th percentile)." Years have one decimal. When the holdings still pay at the end of the 50-year horizon, the figure reads "50+ years".
- Under it, an assumptions line names the number of simulated paths, the Max period of price history (first date to last price date), the horizon in years, and the annual drift and volatility. It is left out when there is no history to show, such as with nothing held.
- The "What-if yearly target (€)" field tries another target without saving it. Type the amount the Dutch way (`30.000`, `30000` or `30000,50`; the same reader as the Settings fields); more than 2 decimals or a negative amount is refused with a message under the field. "Try target" shows the answer for that amount with the line "What-if, not saved."; the yearly target in Settings does not change and no snapshot is made. "Use saved target" appears while a what-if is active and returns to the saved target.
- "Lifetime at each year's saved target" shows the yearly lifetime snapshots, latest year first, as a chart of median and pessimistic years per year (the axis counts years, not euros). Each year is a marked point, so a single saved year still shows as two dots. "Show as table" swaps it for a table with year, target, median and pessimistic ("50+ years" beyond the horizon); "Show as chart" swaps back. "Earlier years" loads the next page.
- States: with no yearly target saved for the current year, the panel links to Settings with "Set a yearly target"; with fewer than 3 shared days of price history it says there is not enough price history; with nothing held the result is 0,0 years for both and the assumptions line is hidden; with no snapshots it says "No yearly snapshots yet."; a failed load shows an error line ("Could not load the longevity projection." or "Could not load the yearly snapshots.") for that part only.
- Recording a sale on this screen refreshes the panel and the snapshots together with the plan, history and baseline. The lifetime snapshot list is then checked about once a second and refreshes as soon as a newer snapshot appears, for at most 10 seconds (best effort), because the snapshot is stored just after the plan; leaving the screen stops the checking. The horizon is shown in whole years.
- The advice notice sits at the bottom: the projection is information, not advice.

## Problems

- A year outside 2000 to 2100, a negative target, a target with more than 2 decimals, or a multiplier outside 0 to 3 or with more than 2 decimals: 422 with the offending field named, nothing saved.
- No session: 401.
