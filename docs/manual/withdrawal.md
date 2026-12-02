# Withdrawal

The withdrawal inputs are your Yearly target for each calendar year and the multipliers that scale a month's amount by the portfolio label. Set them in Settings, under Withdrawal (see [Withdrawal settings](#withdrawal-settings)), or through the API. The plan itself is on the [Withdrawal plan screen](#the-withdrawal-plan-screen). Every API call needs a logged-in session; without one the answer is 401.

## The Withdrawal plan screen

Open **Withdrawal plan** in the menu (address `/withdrawal-plan`). The screen shows the current year's latest plan. Every figure comes from the API; the screen works nothing out itself.

The header shows the year and "rolling plan to December", the age of the prices (a stale chip, "Stale: prices from <date>", when the plan says its prices are stale), a **Plan history** link to the history card and **Withdrawal settings**, which opens Settings on the Withdrawal section.

While the plan loads, grey cards in the shape of the page appear (named "Loading plan"). If it cannot be loaded the screen shows "Could not load the plan."

The [Dashboard](app-shell.md#dashboard) also has two tiles for the plan, **Yearly progress** and **This month's plan**, with the same figures and the same **Record sale of <ETF name>** button.

### No target yet

When the year has no target, the screen shows an empty state below the header: "Set a yearly withdrawal target to get a plan", a sentence on what the plan does (it spreads the target over the months left, scales each month by valuation and suggests which ETFs to sell, how many shares and at what limit price), a **Set yearly target** button that opens Settings on the Withdrawal section (see [Withdrawal settings](#withdrawal-settings)) and the note "Opens Settings › Withdrawal. You can change the target any time."

### Yearly progress

The top-left card:

- "Withdrawn € X of € Y (year)": what you have withdrawn so far and the yearly target.
- A progress bar, "Withdrawn this year". The solid segment is withdrawn divided by target and the hatched segment after it is the projected part (still planned), both taken from the API's shares and never more than full. The bar is hidden when there is no share (target 0).
- Four figures: **Withdrawn** (with "incl. dividends € D" when the year counts dividends), **Still planned** (the months it covers, "nov + dec" or "mar – dec", or "at today's labels" when nothing is planned), **Projected year-end** ("N% of target") and **Short of target** ("not carried into <next year>").
- The note "Soft target — a shortfall is spread over the remaining months, never forced.", plus "Dividends count toward the target (setting)." when the year's dividends setting is on.

### Why card

The top-right card is "Why <month>'s amount" for the current month (or "Why nothing in <month>" when no sale is suggested), with the portfolio label badge. Its lines, each from the API:

- **Still to withdraw on 1 <mon>**, and under it "incl. carried in from <previous month>" when part of that is a shortfall carried in (above 0).
- **÷ months left** (the months, for example "nov, dec" or "mar – dec"), **Base amount** and "× scaling for <label>".
- **<Month> amount** (bold), then "− recorded on <days>" (the sales recorded that month, for example "on 3 nov" or "(3 and 21 nov)") and "− dividends" (counted dividends), each only when above 0. A stored snapshot without the sales/dividends split shows one "− withdrawn" line.
- **Still to sell this month** (≈ for a sale, exact when nothing is sold).

Below it, a help line shows the multipliers with a **Change** link to Settings. When nothing is sold because the portfolio is underpriced, it says "The holdings-weighted portfolio score is <score>. Underpriced ETFs are never sold."

### Month table

**Month by month** has one row per sale line; the month, label and amount cells span the month's lines. Columns: **Month**, **Portfolio label · scaling**, **Suggested amount**, **Sale**, **Shares**, **Limit price**, **≈ Value**, **Status** and the action.

- Past months fold into one summary row: "<first> – <last> <year> · N months · actual withdrawn € S in sales + € D dividends". Press **Show past months** to open them (the button then reads **Hide past months**). Each past month then shows its own label, multiplier and base, the amount withdrawn captioned "withdrawn", and its recorded sales as **Recorded** rows, or "No sale recorded".
- The current month is highlighted, marked "This month" and shows under its amount "€ X recorded" (sales) and "€ D dividends" (when above 0), and "≈ € Y to sell".
- A month with sales shows "€ N not covered (whole shares)" when whole shares leave part of its amount unsold.
- A future month with no sale shows "at today's labels"; December is marked "last month".
- A sale line that changed since the previous plan carries a "was N" badge with the earlier share count.
- A future month that follows a month with nothing to sell, and has an amount carried in, shows **Shortfall spread into <month>** with a sentence on how the unsold amount moves into the month's base.
- The footer says which months use today's labels and limit prices ("December uses today's labels and limit prices; it changes as prices, sales and settings change."; several months read "<First> to <Last> use ..."; omitted when the current month is December) and which ETFs are not needed this month because higher-scored ETFs cover the amount.

### Suggested sales

Each sale line reads: the ETF's name and label, the whole number of shares, the limit price, the approximate value and the status **Planned**. Sell at that price or better. When a Symbol closes at or above its limit price, a notification tells you; see [Limit price alert](notifications.md#limit-price-alert). The Dashboard tile words a sale as "N shares, limit P (≈ € A)".

Each sale line has a **Record sale** button (named "Record sale of <ETF name>" for screen readers); the first is primary, the rest outline or ghost. See [Record a suggested sale](#record-a-suggested-sale).

An ETF left out of the plan appears as "Skipped — <reason>" with one of four reasons:

- underpriced
- no valuation
- no limit price
- no whole share left

### Record a suggested sale

Press **Record sale** on a suggested sale. A side panel titled "Record sale" opens, with the line "Prefilled from the <Month> plan. Change what differs from your broker's fill." It is the Wallet's transaction sheet laid out for a sale, and the type is fixed to sell. The [Dashboard](app-shell.md#dashboard) tile's **Record sale** opens the same sheet. From top to bottom:

- A grey box, "Suggested: sell N shares at limit P ≈ € A", with the advice notice inside it.
- **Symbol**, prefilled with the ETF.
- **Shares** (the suggested whole shares, help "Suggested N. You hold M." when you hold the Symbol) and **Price per share** (the limit price, help "The limit price. Enter the actual fill price if it differs.").
- **Date** (a date field with a calendar, today) and **Fees** ("Broker costs for this order.").
- The footnote "Saved as a sell transaction in your wallet. Net proceeds after fees count toward your yearly target, and the plan recalculates."

Change any value you need, then press **Save** (with a tick). The sale is recorded through `POST /api/v1/withdrawal/sales` (see [Record a sale](#record-a-sale)).

- A **Sale recorded** toast appears at the bottom right, with a close button. When the plan was recalculated it reads "Sale recorded. Plan updated."; when the sale is recorded but the plan could not be recalculated just now, it reads "Sale recorded. The plan will update shortly." and the plan catches up on its own. Under the title it says "N × <ETF> added to your wallet as a sell transaction." with a **View in wallet** link that opens the [Wallet](wallet.md). The plan, Plan history, Baseline comparison and Longevity refresh behind it. The Dashboard tile shows the same toast (it has no status line any more). In the sheet, **Cancel** is an outline button.
- If you sell more shares than you held on the date, the sheet stays open and says "You hold N shares on <date>; you can't sell M." under Shares. **Save** stays enabled; nothing is recorded until the quantity is fixed.

### Nothing to sell this month

When no sale is suggested, the month shows **Nothing to sell this month** ("Nothing to sell" for a future month) and a clause after a dash. Recorded sales stay as **Recorded** rows with a **View in wallet** link, except when the portfolio is underpriced, where the clause names them ("Already recorded: 24 × <ETF> on 3 nov.").

| Reason | Clause on screen |
| --- | --- |
| `no-valuation` | no valuation is available for the ETFs you hold yet. |
| `target-reached` | the yearly target is already reached (shown before `no-valuation`, so a reached target says so even with no valuation). |
| `portfolio-underpriced` | every ETF is underpriced. The page also shows a **Skip this month** notice: nothing is forced, the amount not sold is spread over the months left, and anything short on 31 December is not carried into the next year. |
| `scaled-to-zero` | the multiplier is 0 for the portfolio label. |
| `month-covered` | sales recorded this month already cover its amount. |
| `no-eligible-etf` | no ETF is eligible to sell. |
| `below-one-share` | the amount is less than one share of any eligible ETF. |

### Plan history

**Plan history** is a timeline of the year's recalculations, latest first: the date, then one sentence per entry.

- Sale recorded: "Sale recorded: 10 × <ETF> @ € 98,50 · plan recalculated." followed by the share changes ("<ETF> 12 → 10 shares this month") or what is left for the month.
- Prices updated (the daily update): "no change to the suggestion", or "plan recalculated. <Month> limit prices € P (<ETF>)".
- Yearly target changed: "to € Y (was € X) · plan recalculated."
- Valuation scaling changed: "<label> × a → × b" (with both labels when the label also moved).
- Transactions changed, Valuation settings changed: "· plan recalculated."
- Plan calculated: the year's first plan.

Sales and target changes have a filled dot. An entry made seconds ago carries a **Just now** badge (`isJustNow`, the same check wherever the badge shows). Every entry except "no change to the suggestion" has **View snapshot**, which opens a wide sheet titled "Plan snapshot of <d mmm>" with the entry's sentence, "Withdrawn X of Y (year)" and that plan's month table, read-only (no Record sale buttons). If it cannot be loaded it shows "Could not load the snapshot."

With none the card says "No earlier plans this year." Press **Show older changes** for older entries. If the history cannot be loaded it shows "Could not load the plan history."

A **Prices updated** entry is made by the daily price update, at most one per plan month and only when the plan changed. After a few days offline you get one entry per month covered, not one per day. The first one of a new month also raises a "New plan month" [notification](notifications.md#new-plan-month-alert).

### Plan outcomes

Below the month table a heading, **Plan outcomes** ("Is the approach working, and how long will the money last?"), introduces two cards side by side: [Baseline comparison](#baseline-comparison-panel) and [Longevity](#longevity-panel). They appear whether or not a target is set only where noted below.

### Year switcher and the Next-year preview

Below the header, a switcher named **Plan year** offers this year and next year, taken from `GET /api/v1/withdrawal/years` (the current year and the one after it, never the browser clock). This year is selected and shows the plan described above. The switcher stays hidden until the years have loaded, or if the answer has no second year. The next-year tab is labelled with the year the preview itself returns (its `year`), once loaded, so the tab, the header and the card agree; until then it uses the year from the years list. The chosen tab is kept in the address: next year opens as `/withdrawal-plan?view=next-year`, this year has no `view`, so a reload or a shared link keeps the tab.

The next-year tab shows the [Next-year preview](#next-year-preview) (the endpoint it reads) and only calls that endpoint; the plan, history, Baseline comparison and Longevity cards belong to this year's tab. The header, with **Withdrawal settings**, stays; once the preview has loaded its line reads "<year> · monthly preview" (for example "2027 · monthly preview") instead of the rolling-plan line and the data-age badge. The preview is a card, "Next-year preview <year>", with:

- the Yearly target line ("spread evenly over the twelve months"),
- a table of twelve months with their amounts and a **Total** row, all shown as the API gives them (the screen adds nothing up),
- an **Edit target in Withdrawal settings** button, and
- the note "From 1 January each month's real amount follows the valuation at the time." It shows no ETFs, shares or limit prices.

While it loads a grey card appears (named "Loading next-year preview"); if the request fails the screen shows "Could not load the next-year preview."

**Prefilled.** When next year has no target of its own, an info line reads "Using 2026's target — no target set for 2027 yet" (the years come from the response) with a **Set 2027 target** button that opens Settings on the Withdrawal section. The table is that target spread over twelve months.

**No target.** When neither year has a target, the tab shows an empty state, "Set a yearly withdrawal target to see 2027", with a **Set yearly target** button to Settings > Withdrawal.

After you save a target in [Withdrawal settings](#withdrawal-settings), the preview is fetched again, so going back to the plan shows the new figures without a reload.

The "Estimates based on historical prices, not investment advice." notice appears on both tabs (see [Advice notice](#advice-notice)).

### Advice notice

The page ends with "Estimates based on historical prices, not investment advice." (at the foot of the Month by month card; on the next-year tab, at the foot of the preview card).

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
- Each month also has `portfolio_label` and `multiplier` (a past month keeps the ones it had in the earlier plan, not today's), `base_amount` (the month's share before scaling), `still_to_withdraw_at_start` (the amount left at the start of the month), `months_left` (this month to December, December is 1), `carried_in` (what the previous month meant to take and left unsold; above 0 it is spread over the months left; never more than `still_to_withdraw_at_start`, so a target or scaling cut mid-month lowers it), `not_covered` (the part of the amount the suggested sales do not reach, usually because only whole shares are sold), `not_needed` (eligible ETFs with no sale because earlier ETFs cover the amount, each with `symbol_id`, `label` and `score`) and `recorded` (your sell transactions of that month: `transaction_id`, `symbol_id`, `trade_date`, `shares`, `fill_price`, `net_proceeds`). Recorded sales are read from your transactions each time, so an edit or delete shows at once. A past month also has `withdrawn_sales` and `withdrawn_dividends`. The amounts, base, months left and carried in are null on a past month.
- Each suggested sale has `label`, `score` and, when the share count differs from the previous plan of the year for the same ETF and month, `previous_shares` ("was N"). Null when unchanged or when the earlier plan had no sale for it.
- `GET /api/v1/withdrawal/settings/defaults` returns the default multipliers (overpriced 1.50, on price 0.75, underpriced 0.00). `POST /api/v1/withdrawal/settings/reset` restores them (the underpriced multiplier stays editable afterwards) and returns the settings; the plan recalculates shortly after, and nothing changes when the settings are already the defaults.
- `GET /api/v1/withdrawal/plan/history` lists a year's earlier plans, latest first, with `cursor`, `limit` and `year` (default: the current year; a year outside 2000 to 2100, an invalid cursor or an invalid limit is 422). Each item has `snapshot_id`, `created_at`, `trigger` (`sale-recorded`, `transactions-changed`, `target-changed`, `scaling-changed`, `valuation-settings-changed`, `first-view`), `plan_month`, `target`, `withdrawn_so_far`, `projected_year_end`, `portfolio_label` and `multiplier`. A new entry appears only when something that affects the plan changed. Pass `?year=` to read an earlier year. Each item also has `detail`: `sale` (`symbol_id`, `shares`, `price`; null unless a `sale-recorded` plan stored since spec 14 has it), `previous_target`, `previous_portfolio_label`, `previous_multiplier` (null for the year's first plan), `limit_prices`, `still_to_sell`, `share_changes` (`month`, `symbol_id`, `previous_shares`, `shares`) and `suggestion_unchanged`.
- `GET /api/v1/withdrawal/plan/history/{snapshot_id}` returns one plan of any year as it was made: the fields of `GET /plan` plus `detail`. `recorded` is empty and `prices_stale` is null for it. An unknown id is 404, an id that is not a UUID is 422.

## Next-year preview

`GET /api/v1/withdrawal/plan/next-year` answers "what would next year's withdrawals look like?" before 1 January. It is a preview, not a Withdrawal plan: no suggested sales, no valuation scaling, nothing stored, no plan history entry, no event. It needs a session (401 without one).

- `year` is the year after the current Withdrawal year (the Amsterdam date decides, so on 1 January it moves on: 2027 becomes 2028).
- `status` says where the target came from. `ok`: the year has its own yearly target (a target of 0 counts: twelve months of 0.00). `prefilled`: it has none, so the current year's target is used, and `target_year` is that current year. `no-target`: neither year has one; `target` and `target_year` are null and `months` is empty.
- `target` and `total` are EUR with two decimals. `months` has twelve items, `month` (`YYYY-MM`) and `amount`. January to November are the target divided by 12, rounded to cents; December takes what is left, so the months add up to the target exactly. `total` is that sum, computed by the server. Example: 10 000.00 gives eleven months of 833.33 and a December of 833.37.
- Tiny targets: when eleven rounded months would add up to more than the target, the monthly amount is rounded down to the cent instead, so December is never negative. This applies to targets of 0.07 to 0.10, 0.18 to 0.21, 0.31 to 0.32 and 0.42 to 0.43 EUR. Every other target uses the plain rounding.
- Nothing recalculates it; each call reads the two yearly targets again.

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
- `plan_pending` is true when the sale is recorded but the plan could not be recalculated just now. The body then holds the latest stored plan. A year with a target and no stored plan answers `status` `ok` with no snapshot and empty `months`; `no-target` is answered only when the year has no target. The response still shows the year's recorded sales (including the one just made) and the stale-prices state (`prices_stale`), read live as for `GET /plan`; if those reads fail it falls back to the bare stored plan. The plan catches up shortly and the sale is never lost. Once the sale is recorded, nothing after it turns into a 5xx, except a lost database connection when the request commits.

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

The left card of Plan outcomes is **Baseline comparison**. It appears whether or not a yearly target is set, because the baseline compares your recorded sales and does not use the target. All figures come from the API; the screen calculates nothing.

- Under the heading, "Your actual sales against selling the same total in equal monthly amounts, at each month's first trading-day close, from the same ETFs in the same proportions." A switch beside the heading, **Chart** and **Show as table**, picks the view.
- One figure per year, oldest first, captioned "2025 · full year", "2026 · Jan–Nov so far" or "2024 · Mar–Dec". "Full year" is used only for January to December; the year in progress is always the plan year, in December too (so December reads "Jan–Dec so far"). Its value is your proceeds minus the baseline proceeds in euros and percent (green when you beat the baseline, red when not), with "more than the baseline", "less than the baseline", "same as the baseline" or, for the year in progress, "partial year".
- **Chart** view: a bar chart of that difference per year (axis in whole euros with Dutch grouping, "€ 12.000"). The year in progress is hatched; the caption says "Hatched: year in progress." **Show as table** drops the chart and keeps the figures and the tables.
- A year table, "Baseline by year": per year the proceeds actual · baseline and the difference in euros and percent. A partial year carries a month-range badge.
- A year with sales but no ETF with closes to compare shows "No comparison" with a dash, a dash for its figure with "no ETF had closes to compare", and no bar. The screen never shows € 0,00 for it.
- Per-ETF blocks stay under both views, one per year ("<year> by ETF"): four columns: ETF, Avg sale price (actual · baseline), Proceeds (actual · baseline) and Difference with its percent, and a Total row. Average prices show 2 decimals. A year with no comparison shows a single dash in its Total. A positive difference means your timing beat the baseline. A value that does not exist is an em dash.
- A month without a first-trading-day close is flagged under the year's blocks, naming the ETF and the month: "first trading day not reached yet" for the current month, or "no close stored" for a past month the stored prices do not cover.
- An ETF with no close at all in the range shows its actual figures, dashes for the baseline and "No closes in this range, so no comparison", and is left out of the Total row, with the note "Totals cover compared ETFs only; an ETF without closes is left out."
- "Sales come from the wallet: recorded here, added by hand or imported. Dividends are left out of both sides."
- With no sales at all the card says **No sales yet** with a sentence on what it will compare after your first recorded sale and a **Go to this month's plan** button that jumps to the Month by month heading. If earlier years have sales but the current year has none, a line "<year>: no sales yet, so there is nothing to compare." appears above them.
- While loading, grey blocks named "Loading baseline comparison" appear. If the baseline cannot be loaded, the card shows the problem's message (for a Symbol quoted in another currency: "<Symbol> is quoted in <CUR>; the app handles EUR only."), or "Could not load the baseline comparison." when there is none.
- The card loads the latest years first; **Earlier years** loads the next page.
- Recording a sale on this screen refreshes the card together with the plan and history.
- The advice notice sits at the bottom: the comparison is information, not advice.

## Longevity

How long your current holdings can pay a yearly target, as equal monthly withdrawals. It is a projection from past price history, not a promise.

`GET /api/v1/withdrawal/longevity` answers at the current year's saved target. Add `?target=` (EUR, 0 or more, at most 2 decimals) to ask a what-if: that target is used for this answer only and is never stored. A negative target or one with more than 2 decimals is 422 with the field named; no session is 401.

- `status` is `ok`, `no-target` (no target passed and the current Amsterdam year has none saved) or `no-history` (you hold something, but the held ETFs share fewer than 3 days of closes). All three are 200; with the last two there is no `median` or `pessimistic`.
- With `ok`, `median` and `pessimistic` (the 10th percentile) each give `years` (1 decimal), `months` and `beyond_horizon`. When the holdings still pay at the end of the 600-month horizon, `beyond_horizon` is true and `years` is 50.0: show it as "50+". With no holdings both cases are 0 years.
- `median_zero_year` is the first calendar year in which the median projected value reaches zero, or null when it never does within the horizon.
- The answer also has `target`, `what_if`, `paths` (10,000), `horizon_months` (600), `pessimistic_percentile`, `history_start`, `last_price_date`, `drift_annual` and `volatility_annual` (the last four are empty with no holdings).
- `median` and `pessimistic` also give `until_year`, the End year: the calendar year the money runs out in, counted from the current month ("until about 2045"); for a lifetime beyond the horizon it is the year the horizon ends, shown with `beyond_horizon`.
- `percentiles` lists, per calendar year from the current one, the 10th, 50th and 90th percentile (`p10`, `p50`, `p90`, EUR, 2 decimals, at most EUR 10^15) of the projected value after that many years of withdrawals; the current year is today's value. Empty without a projection.
- Assumptions: `holdings_value` (the start value, 0 with no holdings), `monthly_withdrawal` (target / 12), `seeded` (true: same inputs, same answer) and `inflation_adjusted` (false: the withdrawals are not adjusted for inflation); the first two are null without a projection.
- The withdrawal is the target divided by 12, rounded to the cent. The projection starts from the last value of your holdings' combined daily series (current shares times the last stored close of each ETF, over the days all held ETFs have a close). If a held ETF lacks the latest close, the start value lags by those days; `last_price_date` shows the as-of date.
- The same holdings, target and last price date always give the same answer. Results are kept in memory, per app, keyed on holdings, target, paths, horizon and the price-history stamp (first day, last day and row count of each held ETF's closes), so a repeat is instant. A change in holdings or target, a new close or a backfill computes a new answer. A corrected close on a day already stored does not change the stamp, so the old answer can stay cached until the app restarts; this is accepted. The cache is cleared when the app restarts.

`GET /api/v1/withdrawal/lifetime-snapshots` lists the saved Lifetime snapshots: one per year, latest year first, with `cursor` and `limit` (an invalid cursor or limit is 422). Each item has `year`, `target`, `median`, `pessimistic` (as above), `horizon_months` and `computed_at`. A snapshot is made at the year's saved target each time the plan recalculates and replaces that year's earlier one; only the current year's snapshot is refreshed (the projection runs on today's holdings), so earlier years keep what they had. Nothing is stored for a year with no target or when there is not enough price history, and a what-if never creates one.

### Longevity panel

The right card of Plan outcomes is **Longevity**. All figures come from the API; the screen calculates nothing. The "lifetime at each year's saved target" snapshots are no longer shown on this screen (the API for them stays).

- The result sentence reads, for example, "At €30.000,00 a year, the portfolio is projected to last about **19 years** (median), **12 years** (pessimistic, 10th percentile)." Whole years are rounded down (19.6 reads 19). When the holdings still pay at the end of the 50-year horizon, the figure reads "50+ years".
- The table stops at the first year the median runs out (`median_zero_year` on the longevity response, null when it never does), with a final "runs out" row. Two boxes repeat the figures: **Median** and **Pessimistic (10th percentile)**, each with "until about <year>" unless the lifetime is beyond the horizon.
- **Chart** view (the switch beside the heading, **Chart** and **Show as table**): a fan chart of the projected portfolio value, the 10th to 90th percentile as a shaded band and the median as a line. The value axis uses thousands ("€ 200k", "€ 1.500k"). The year axis is named "Years counted from this month": a point labelled with a calendar year is the value after that many full years from this month. Two chips above the chart, **Median** and **10th–90th percentile**, show or hide each. **Show as table** swaps the chart for a table, "Projected portfolio value": Year, 10th percentile, Median and 90th percentile.
- The field **Try another yearly target**, with the help "Doesn't change your plan or settings.", tries another target without saving it. It starts with the saved target. Type the amount the Dutch way (`30.000`, `30000` or `30000,50`; the same reader as the Settings fields); more than 2 decimals or a negative amount shows "Enter a valid amount, for example 30000 or 30000,50." **Project** shows the answer for that amount with the line "What-if, not saved."; the yearly target in Settings does not change and no snapshot is made. **Use saved target** appears while a what-if is active and returns to the saved target.
- Under the card, an **Assumptions:** line names the number of simulated paths over the Max period of price history (first and last year), the monthly withdrawal, the current holdings, the horizon in years and "no inflation adjustment". It is left out when there is no history to show, such as with nothing held.
- States: with no yearly target saved for the current year, the card links to Settings with "Set a yearly target"; with fewer than 3 shared days of price history it says there is not enough price history; with nothing held the result is 0 years for both; while loading, grey blocks named "Loading longevity" appear; a failed load shows the API's problem detail, or "Could not load the longevity projection." when there is none
- Recording a sale on this screen refreshes the card together with the plan, history and baseline.
- The advice notice sits at the bottom: the projection is information, not advice.

## Problems

- A year outside 2000 to 2100, a negative target, a target with more than 2 decimals, or a multiplier outside 0 to 3 or with more than 2 decimals: 422 with the offending field named, nothing saved.
- No session: 401.
