# Design audit 10: Withdrawal Plan (D09)

## Visual check

Image pairs compared (design `designshots/` vs app `shots/`):
- `withdrawal--Main.png` vs `desktop-withdrawal-plan.png`.
- `withdrawal--Main.png` (Baseline year table, shown beside the chart) and `Main.dc.html` source vs `state-withdrawal-plan-tables.png` (recaptured: both Plan outcomes panels switched to tables). The design has no Longevity table view in any artboard or source.
- `withdrawal--Main.png` / `withdrawal--Outcomes-no-sales.png` (Longevity what-if control) vs `state-withdrawal-plan-what-if.png` (what-if target 30000 tried, tables still shown).
- `withdrawal--Sale-recorded.png` vs `state-withdrawal-sale-recorded.png` and `state-withdrawal-plan-after-sale.png`.
- `withdrawal--Plan-empty.png` vs `empty-withdrawal-plan.png`.
- `withdrawal--Record-sale.png` vs `state-withdrawal-record-sale.png`.
- `withdrawal--Record-sale-error.png` vs `state-withdrawal-record-sale-oversell.png` and `state-withdrawal-record-sale-oversell-after-save.png`.
- `withdrawal--Outcomes-no-sales.png` vs `empty-withdrawal-plan.png` (baseline no-sales line) and `desktop-withdrawal-plan.png` ("2026: no sales yet" line).
- App-only, no design counterpart: `state-loading-withdrawal-plan.png` (plain "Loading plan…" line plus the page advice), `phone-withdrawal-plan.png` (not judged: design is desktop-only; for the record, the per-ETF baseline table overflows its card at phone width).

Counts over the 78 existing findings: 69 confirmed, 6 not visible (WP-04, WP-28, WP-29, WP-30, WP-36, WP-77), 3 corrected (WP-08, WP-44, WP-65), 0 removed as wrong. New findings: 7 (WP-79V to WP-85V). After the recapture, WP-43 moved from not visible to confirmed; WP-39, WP-44, WP-53 and WP-54 got more visual detail.

Design states with no app image, so source-only: `Plan-nothing-to-sell` (WP-28 to WP-30 and the nothing-to-sell variants of WP-09, WP-11, WP-26) and the plan-history paging button (WP-36; the app history shows three entries and no paging button). The Longevity "Show as table" view has an app image but no design, so it is not judged beyond WP-53.

Design: https://claude.ai/artifact/T11Bz5ZhwnJrHiGjb9RAnz (version 1795880890-f75b). Artboards read: `Main.dc.html` (filled), `Sale-recorded.dc.html`, `Plan-nothing-to-sell.dc.html`, `Plan-empty.dc.html`, `Record-sale.dc.html`, `Record-sale-error.dc.html`, `Outcomes-no-sales.dc.html`, plus `tokens.css`, `ds/etfplanner/components/bundle.css`, `ds/etfplanner/tokens.json`. Every `renderVals()` returns `{}`, so all values are static markup.

Code: `frontend/src/features/withdrawal/*`, `frontend/src/features/wallet/TransactionFormSheet.tsx` (the Record sale sheet the page opens), `frontend/src/features/valuation/ValuationLabelBadge.tsx`, `frontend/src/features/shell/PageHeader.tsx`, `frontend/src/components/*`, `frontend/src/index.css`, `frontend/src/lib/format.ts`. API: `openapi.json`, `frontend/src/api/generated/types.gen.ts`.

Paths below are relative to `frontend/src/` unless they start with `docs/` or `backend/`.

Spec conflicts: none found in D09. Two related points come from spec 11 (not D09). They are noted on WP-44 and WP-45 for the owner.

---

## 1. Page header

### WP-01: Meta line under the title
- Category: wrong copy · Severity: high
- Design: every plan artboard has `<div class="meta"><span>2026 · rolling plan to December</span><span>·</span><span class="ep-age">…Prices as of 21 nov, 18:35</span></div>`. `Plan-empty.dc.html` has only `<span>2026</span>` plus the age chip.
- App: `features/withdrawal/WithdrawalPlanPage.tsx:285-288` passes `description="What to sell each month to reach your yearly target."`, which is not in the design. There is no year text and no "rolling plan to December" text.
- Fix: replace the description with the year meta line ("<year> · rolling plan to December"; only "<year>" when there is no target) and the age chip.
- Visual: confirmed

### WP-02: "Prices as of" age chip
- Category: missing element / needs backend · Severity: medium
- Design: `.ep-age` chip with a clock icon, "Prices as of 21 nov, 18:35" (24px high, muted background, border, 12px/500).
- App: none on this page. `components/DataAgeBadge.tsx` exists but is not used here. Its format is also different: "Prices as of 21 nov 2026, 18:35 · 2 h old" (`DataAgeBadge.tsx:49-51`).
- Needs backend: `PlanResponse` has no price as-of field. `HoldingsResponse.prices_as_of` (portfolio module) exists and could be used, but the plan should carry the price stamp it was calculated with. Proposed: `prices_as_of` on `PlanResponse` (withdrawal module).
- Fix: render an ep-age style chip in the meta line from a plan `prices_as_of` field.
- Visual: confirmed

### WP-03: Header actions
- Category: missing element · Severity: high
- Design: on the right, `<a class="ep-btn ep-btn-ghost" href="#history">Plan history</a>` and `<a class="ep-btn ep-btn-outline" href="#settings"><svg …gear…>Withdrawal settings</a>`. `Plan-empty` has only "Withdrawal settings".
- App: `WithdrawalPlanPage.tsx:285-288` passes no `actions`, so there are no buttons. `PageHeader.tsx:19` supports `actions`.
- Fix: add a ghost "Plan history" button (scrolls to the history card) and an outline "Withdrawal settings" button with an icon, linking to `SETTINGS_LINK`. Hide "Plan history" when there is no target.
- Visual: confirmed

### WP-04: Header alignment
- Category: wrong style/token · Severity: low
- Design: `.ep-pagehead { align-items: flex-end; min-height: 64px }`, and the meta line has `margin-top: 4px; font-size: 13px`.
- App: `features/shell/PageHeader.tsx:14` uses `items-start … pb-6`.
- Fix: align the actions to the bottom, with a 64px minimum height.
- Visual: not visible (the app header has no actions to align; top alignment and pb-6 cannot be compared without them)

## 2. Page layout

### WP-05: Grid layout
- Category: wrong structure · Severity: high
- Design (`Main.dc.html`): `.ep-grid`, 12 columns with a 16px gap. Yearly progress is `span-8` beside "Why November's amount" at `span-4`. Month by month is `span-12`. Plan history is `span-12`. Then a "Plan outcomes" heading, with Baseline comparison at `span-7` beside Longevity at `span-5`.
- App: `WithdrawalPlanPage.tsx:283-320` stacks every section full width (`mb-6`/`mt-6`).
- Fix: use a 12-column grid with the spans above.
- Visual: confirmed

## 3. Yearly progress card

### WP-06: Heading
- Category: wrong copy · Severity: medium
- Design: `<div class="ep-kpi-label"><h2>Yearly progress</h2><span class="ep-small">2026</span></div>` (13px/500 muted label, with the year on the right).
- App: `WithdrawalPlanPage.tsx:43-45` shows "Progress" (`text-lg font-semibold`) with no year.
- Fix: rename it to "Yearly progress", use the KPI label style and put the year on the right.
- Visual: confirmed

### WP-07: Headline value style
- Category: wrong style/token · Severity: medium
- Design: `.ep-kpi-value` (28px/36px, weight 600) "Withdrawn € 14.200,00", followed by `<span class="ep-muted" style="font-size:16px;font-weight:400">of € 24.000,00 (2026)</span>`.
- App: `WithdrawalPlanPage.tsx:46-52` uses `text-xl font-semibold` for the whole sentence. "of … (2026)" is not muted or smaller.
- Fix: 28px for the withdrawn figure; render "of target (year)" muted at 16px regular.
- Visual: confirmed

### WP-08: Progress bar
- Category: wrong structure / needs backend · Severity: high
- Design: `.ep-progress` (12px high, full radius, muted track with a border). It has a primary fill `<i style="width:59.2%">` and a hatched "still planned" segment `<em style="left:59.2%;width:32.6%">` (`repeating-linear-gradient(135deg,var(--chart-zoom) 0 3px,transparent 3px 6px)`).
- App: `WithdrawalPlanPage.tsx:53-60` uses a native `<progress className="mt-2 h-2 w-full">` (8px, browser styling: flat mid-grey track, default bright-green fill, square ends) with no planned segment.
- Needs backend: the planned share of the target is not in `PlanSummary` (it has only `progress`, `projected_year_end`, `shortfall`, `target`, `withdrawn_so_far`). Proposed: `still_planned` and `planned_progress` on `PlanSummary` (withdrawal module).
- Fix: build a div bar with the primary fill and the hatched planned segment.
- Visual: corrected — the native `<progress>` renders as an 8px flat mid-grey track whose fill is the browser default bright green (state-withdrawal-sale-recorded.png, state-withdrawal-plan-after-sale.png), not the primary navy; at 0 withdrawn (desktop-withdrawal-plan.png) the bar reads as a solid grey full bar. Design: 12px rounded bar, navy fill plus hatched planned segment (withdrawal--Main.png).

### WP-09: Four-figure breakdown
- Category: missing element / needs backend · Severity: high
- Design: a 4-column grid:
  - "Withdrawn" (primary swatch), the amount, then "incl. dividends € 250,00".
  - "Still planned" (hatched swatch), the amount, then "nov + dec" (or "at today's labels" in nothing-to-sell).
  - "Projected year-end", the amount, then "92% of target".
  - "Short of target", the amount, then "not carried into 2027".
  - Each label is `.ep-caption` (12px/500 muted) and each value is `.num` at weight 600.
- App: `WithdrawalPlanPage.tsx:61-66` has a 2-column `<dl>` with only "Projected year-end" and "Shortfall". Withdrawn, Still planned, the swatches and every sub-line are missing. The label reads "Shortfall", not "Short of target".
- Needs backend: dividends included in withdrawn, still planned (sum of planned proceeds for the remaining months), and projected year-end as a fraction of the target are missing from `PlanSummary`. Proposed fields on `PlanSummary` (withdrawal module): `dividends_included`, `still_planned`, `projected_progress`. "not carried into 2027" is year + 1 (presentation).
- Fix: render the 4-figure grid with the swatches and sub-lines.
- Visual: confirmed

### WP-10: Footnote
- Category: wrong copy / wrong style · Severity: low
- Design: `<p class="ep-small ep-muted" style="padding-top:12px;border-top:1px solid var(--border)">Soft target — a shortfall is spread over the remaining months, never forced. Dividends count toward the target (setting).</p>`
- App: `WithdrawalPlanPage.tsx:67-69` says "Soft target: a shortfall is spread over the remaining months, never forced." It has a colon instead of an em dash, no dividends sentence and no top border.
- Data: `WithdrawalYearResponse.dividends_count` (`GET /api/v1/withdrawal/years/{year}`) can drive the dividends sentence.
- Fix: use the design copy with a top divider. Show the dividends sentence according to the setting.
- Visual: confirmed

## 4. "Why November's amount" card

### WP-11: Explanation card
- Category: missing element / needs backend · Severity: high
- Design (`Main.dc.html` lines 68-80): a `span-4` card.
  - Header: `<h2 class="ep-h3">Why November's amount</h2>` plus `<span class="ep-val ep-val-on">On price <span class="score">+18</span></span>`.
  - A `<dl>`: "Still to withdraw on 1 nov", "÷ months left (nov, dec) ÷ 2", "Base amount", "× scaling for On price × 0,75", "November amount" (bold, with a top border), "− recorded on 3 nov −€ 2.717,76", "Still to sell this month ≈ € 1.976,40" (bold).
  - Help line: "Portfolio score is the holdings-weighted score of your ETFs. Multipliers: Overpriced × 1,5 · On price × 0,75 · Underpriced × 0. Change", where "Change" links to settings.
  - `Sale-recorded` shows "− recorded (3 and 21 nov)". `Plan-nothing-to-sell` shows "Why nothing in November" with "Underpriced −36", "× 0" and "Still to sell this month € 0,00". Its help text is "Prices fell after the 3 nov sale; the holdings-weighted portfolio score is now −36. Underpriced ETFs are never sold."
- App: no such card anywhere in `WithdrawalPlanPage.tsx`.
- API: available are `portfolio_label`, `portfolio_score`, `multiplier`, `month.amount`, `month.withdrawn`, `month.still_to_sell`, and all three multipliers from `GET /api/v1/withdrawal/settings` (`scaling`).
- Needs backend: the amount still to withdraw at the start of the month, the months left, the base amount, and the dates of the sales recorded this month. Proposed fields on `PlanMonthResponse` (withdrawal module): `still_to_withdraw_at_start`, `months_left`, `base_amount`, `recorded_sale_dates`. The nothing-to-sell explanation sentence would also need a reason or score-change field.
- Fix: add the card with the label/score badge, the calculation list and the multipliers help line.
- Visual: confirmed

## 5. Month by month table

### WP-12: Table card and heading
- Category: wrong structure · Severity: high
- Design: `<section class="ep-card span-12" style="padding:0">`. Its head is `<h2 class="ep-h3">Month by month</h2>` plus a help line: "Most overpriced ETF first. Whole shares. The limit price is the high target for a 1-month sell window. Place the limit order at your broker, then record the sale."
- App: `WithdrawalPlanPage.tsx:170-185` renders a bare `<table aria-label="Monthly plan …">` outside any Card, with no heading and no help line.
- Fix: wrap the table in a card with the heading and help text.
- Visual: confirmed

### WP-13: Columns
- Category: wrong structure · Severity: high
- Design: 9 columns: "Month" (120px), "Portfolio label · scaling" (150px), "Suggested amount" (right, 130px), "Sale", "Shares" (right), "Limit price" (right), "≈ Value" (right), "Status", and a visually hidden "Action".
- App: `WithdrawalPlanPage.tsx:171-178` has 4 columns: "Month", "Portfolio label", "Suggested amount", "Sales". Shares, limit and amount are run together in one text cell (`PlanBits.tsx:45-56`).
- Fix: one `<tr>` per sale line, with rowspan month cells as in the design, and the 9 columns.
- Visual: confirmed

### WP-14: Table styling
- Category: wrong style/token · Severity: medium
- Design: `.ep-table`, 13px/18px.
  - Headers: 12px/500, muted foreground on a `--muted` background, 36px high, with a bottom border.
  - Cells: 40px high, 12px horizontal padding, bottom border, `--accent` background on row hover.
  - The table has a top border.
- App: `WithdrawalPlanPage.tsx:170-177` uses `text-sm`, `py-1 pr-3` headers with no background, and `border-b py-2` rows.
- Fix: apply the ep-table styles (a shared table style).
- Visual: confirmed

### WP-15: Past months
- Category: wrong structure / needs backend · Severity: high
- Design: a single summary row on `--muted`: "**Jan – Oct 2026** · 10 months · actual withdrawn **€ 11.232,24** in sales + € 250,00 dividends", with a ghost small button "Show past months" (chevron icon, `aria-expanded="false"`).
- App: `WithdrawalPlanPage.tsx:127-132` renders every past month as its own row with an empty label cell, the amount and "Withdrawn". There is no collapse and no toggle.
- Needs backend: the split of past withdrawals into sales and dividends. `PlanMonthResponse` has only `withdrawn`. Proposed: `withdrawn_sales` and `withdrawn_dividends` per month, or past-months totals on `PlanResponse` (withdrawal module).
- Fix: collapse the past months into the summary row with an expand toggle.
- Visual: confirmed

### WP-16: Month cell
- Category: wrong copy / wrong style · Severity: medium
- Design:
  - `<b>Nov 2026</b>` with `<span class="ep-badge ep-badge-info">This month</span>` under it (info-subtle background, info text and border, 22px high).
  - December: `<b>Dec 2026</b><span class="ep-small ep-muted">last month</span>`.
- App: `WithdrawalPlanPage.tsx:123-126` shows "Nov" (no year, from `text.ts:40`) with `<span className="ml-2 text-xs">This month</span>` inline. That text is plain, not a badge. There is no "last month" caption.
- Fix: show "Mon YYYY", put the info badge under it, and add "last month" for December. `components/ui/badge.tsx` needs an info variant.
- Visual: confirmed

### WP-17: Current-month emphasis
- Category: wrong style/token · Severity: medium
- Design: `tr.ep-current td { background: var(--target-source-subtle) }` (#e9eef5), and `td:first-child { box-shadow: inset 3px 0 0 var(--primary) }`.
- App: `WithdrawalPlanPage.tsx:121` uses `bg-muted font-medium` (it bolds the whole row) with no left bar.
- Fix: use the target-source-subtle background and a 3px primary left bar. Do not bold the whole row.
- Visual: confirmed

### WP-18: Label and scaling per month
- Category: needs backend / wrong structure · Severity: high
- Design: each month has its own `<span class="ep-val …">On price</span>`, then `<div class="num" style="font-weight:600">× 0,75</div>`, then `<div class="ep-small ep-muted">base € 6.258,88</div>`.
- App: `WithdrawalPlanPage.tsx:135-140` repeats the plan-level `plan.portfolio_label` and `plan.multiplier` inline for every non-past month. There is no base line.
- Needs backend: `PlanMonthResponse` has no `portfolio_label`, `multiplier` or `base_amount`. Proposed: add these per month (withdrawal module).
- Fix: render the label badge, the multiplier on its own line (weight 600) and the base amount, per month.
- Visual: confirmed

### WP-19: Suggested amount sub-lines
- Category: wrong copy · Severity: medium
- Design: `<b>€ 4.694,16</b>`, then `<span class="ep-small ep-muted">€ 2.717,76 recorded</span>`, then `<span class="ep-small" style="font-weight:500">≈ € 1.976,40 to sell</span>`, each on its own line.
- App: `WithdrawalPlanPage.tsx:141-149` shows the amount, then one line: "Withdrawn €X, still to sell €Y".
- Fix: use three stacked lines: amount (bold), "€X recorded" (muted), "≈ €Y to sell" (weight 500).
- Visual: confirmed

### WP-20: "Not covered" amount on future months
- Category: missing element / needs backend · Severity: medium
- Design (December): `<span class="ep-small ep-muted">€ 0,90 not covered</span><span class="ep-small ep-muted">(whole shares)</span>`.
- App: not shown.
- Needs backend: the uncovered remainder (amount − planned proceeds). The frontend must not subtract. Proposed: `not_covered` on `PlanMonthResponse` (withdrawal module).
- Fix: show the not-covered line when it is above zero.
- Visual: confirmed

### WP-21: Recorded-sale rows
- Category: missing element / needs backend · Severity: high
- Design: a row for each sale already recorded this month:
  - Sale cell: `<div class="ep-sym"><b>Example Health Care Sector UCITS ETF</b><span>XS0000FAKE03 · sold 3 nov</span></div>`.
  - Shares: "24".
  - Limit price cell: `<td class="r num ep-muted">€ 113,49 <span class="ep-small">fill</span></td>`.
  - Value cell: "€ 2.717,76 <span class="ep-small ep-muted">net</span>".
  - Status: `<span class="ep-badge ep-badge-success">✓ Recorded</span>`.
  - Action: `<a class="ep-small">View in wallet</a>`.
- App: there are no recorded rows. `PlanMonthResponse` carries only `sales` (suggested), `skipped` and a `withdrawn` total.
- Needs backend: the recorded sales per month (symbol, shares, fill price, net proceeds, trade date, transaction id). Proposed: `recorded: RecordedSaleResponse[]` on `PlanMonthResponse` (withdrawal module, read from the portfolio module's published interface).
- Fix: render the recorded rows with the success badge and a link to the wallet.
- Visual: confirmed

### WP-22: Suggested sale line
- Category: wrong structure / needs backend · Severity: high
- Design: the Sale cell is `<div class="ep-sym"><b>Example S&P 500 UCITS ETF (Acc)</b><span>XS0000FAKE01</span></div>`. The ISIN is in mono 11px muted. Beside it is `<span class="ep-val ep-val-over">Overpriced <span class="score">+47</span></span>`. Shares, limit price and value are in separate right-aligned cells. In the current month, shares and limit price are weight 600.
- App: `features/withdrawal/PlanBits.tsx:45-56` renders one line: "**Name** 12 shares, limit €98,40 (≈ €1.180,80)". There is no ISIN and no valuation badge or score.
- API: the ISIN is available (`SymbolView.isin` via `useAllSymbols`).
- Needs backend: the per-ETF label and score are not on `SuggestedSaleResponse` or `SkippedEtfResponse`. `GET /api/v1/valuation/labels` (`LabelResponse.label`, `score`) gives current labels, but they may differ from the plan snapshot. Proposed: `label` and `score` on `SuggestedSaleResponse` and `SkippedEtfResponse` (withdrawal module).
- Fix: show the name with the ISIN below, the label badge with the score, and separate numeric cells.
- Visual: confirmed

### WP-23: Status column
- Category: missing element · Severity: medium
- Design: `<span class="ep-badge ep-badge-outline">Planned</span>` on each suggested line, and "Recorded" (success) on recorded lines.
- App: none.
- Fix: add the Status column with outline/success badges.
- Visual: confirmed

### WP-24: Record sale button
- Category: wrong style/token · Severity: medium
- Design: small buttons (`ep-btn-sm`, 32px).
  - First current-month line: `ep-btn-default` with a check icon and "Record sale".
  - Other current-month lines: `ep-btn-outline`.
  - Future-month lines: `ep-btn-ghost`.
  - In `Sale-recorded`, the next open line becomes default with the icon.
- App: `PlanBits.tsx:53-55` renders `<Button>` default size (36px) and primary variant on every line, with no icon. `components/ui/button.tsx:9-19` has no `sm` size and no `ghost` variant.
- Fix: add `sm` and `ghost` to Button. Use default with an icon for the first open current-month line, outline for the others, and ghost for future months.
- Visual: confirmed (every line, current and December, has a filled teal 36px "Record sale" button with no icon)

### WP-25: Skipped ETF row
- Category: wrong copy / wrong structure · Severity: medium
- Design: a full row. The name is muted (`color: var(--muted-foreground)`), with the ISIN and `<span class="ep-val ep-val-under">Underpriced <span class="score">−41</span></span>`. Shares, limit and value show "—" (muted, right-aligned). Status and Action are merged: `<td colspan="2"><span class="ep-small ep-muted">Skipped — underpriced</span></td>`.
- App: `WithdrawalPlanPage.tsx:95-99` renders `<div class="text-muted-foreground">Name Skipped: underpriced</div>` inside the single Sales cell. It uses a colon, not an em dash, and has no badge, no score and no dashes.
- Fix: render a table row as designed, with the text "Skipped — <reason>".
- Visual: confirmed

### WP-26: Table footer
- Category: missing element / needs backend · Severity: medium
- Design: footer (`border-top`, padding 12px 20px 16px):
  - `<p class="ep-help">December uses today's labels and limit prices; it changes as prices, sales and settings change. Example Health Care Sector UCITS ETF (On price, +8) isn't needed this month: the higher-scored ETFs cover the amount.</p>`
  - Then an `.ep-advice` box.
- App: no footer. The advice notice is a plain paragraph at the bottom of the page (`WithdrawalPlanPage.tsx:319`).
- Needs backend: ETFs that are eligible but not needed this month (with label and score) are not in `PlanMonthResponse`. Proposed: `not_needed: [{symbol_id, label, score}]` (withdrawal module).
- Fix: add the footer help, the not-needed sentence and the advice box inside the table card.
- Visual: confirmed

### WP-27: Advice notice
- Category: wrong style/token · Severity: medium
- Design: `.ep-advice`, a flex row with an info-circle icon (14px), 8px 12px padding, radius 6px, `--muted` background, muted foreground, 12px/16px. It appears in the month-table footer, the Baseline card, the Longevity card and the Record-sale suggestion box (`.ep-advice-inline`, no background).
- App: `features/withdrawal/PlanBits.tsx:12-14` renders `<p class="text-sm text-muted-foreground">` (14px, no icon, no box). The page renders one extra at the bottom of the page (`WithdrawalPlanPage.tsx:319`), a place the design does not use.
- Fix: restyle AdviceNotice to ep-advice (with an inline variant). Move the page-level one into the month-table card.
- Visual: confirmed (the app shows the plain advice line three times: end of Baseline card, end of Longevity card and again below the page, desktop-withdrawal-plan.png)

## 6. Nothing to sell state (`Plan-nothing-to-sell.dc.html`)

### WP-28: "Skip this month" alert
- Category: missing state · Severity: high
- Design: under the header, `<div class="ep-alert ep-alert-info" role="status">` with an info icon, `<p class="ep-alert-title">Skip this month</p>` and the text "Every ETF you hold is underpriced, so the plan suggests no sale in November. Nothing is forced: the amount not sold is spread over the months left, and anything still short on 31 December is not carried into 2027."
- App: no alert. The only signal is the `NothingToSell` text in the table cell (`WithdrawalPlanPage.tsx:100`).
- API: the reason `portfolio-underpriced` is available on the current month's `nothing_to_sell`.
- Fix: show the info alert when the current month's `nothing_to_sell` is `portfolio-underpriced`.
- Visual: not visible (no app image of the nothing-to-sell state)

### WP-29: Nothing-to-sell row in the table
- Category: wrong copy / wrong structure · Severity: medium
- Design: the first row spans the 6 sale columns. It has a muted circle-minus icon (`color: var(--valuation-underpriced)`), **Nothing to sell this month**, then `<span class="ep-small ep-muted">— every ETF is underpriced. Already recorded: 24 × Example Health Care Sector on 3 nov.</span>`. Each held ETF still follows as a skipped row with its score.
- App: `PlanBits.tsx:61-68` shows "Nothing to sell this month" (`font-medium`) above "The portfolio is underpriced, so selling waits for a better price." (`text.ts:13`). There is no icon and no "Already recorded" text.
- Needs backend: the recorded sales (same as WP-21).
- Fix: use one inline row with the icon. Change the copy to "— every ETF is underpriced." and add the already-recorded sentence.
- Visual: not visible (no app image of the nothing-to-sell state)

### WP-30: Shortfall spread into December
- Category: missing state / needs backend · Severity: medium
- Design: the December row shows "Underpriced", "× 0", "base € 9.800,00", "€ 0,00", "at today's labels". Its sale cell spans the columns: **Shortfall spread into December**, then "November's unsold € 1.976,40 moves into December's base, which is now everything still to withdraw (€ 9.800,00). If an ETF is On price or Overpriced in December, the plan suggests a sale scaled to its label. If not, nothing is sold and the shortfall ends with the year."
- App: no such row or explanation.
- Needs backend: the amount carried over from the previous month (`carried_in` on `PlanMonthResponse`), plus the per-month base and label from WP-18.
- Fix: render the shortfall explanation row when the carried-in amount is above zero.
- Visual: not visible (no app image of the nothing-to-sell state)

Variants of the nothing-to-sell state that belong to other findings: the progress figures ("Still planned € 0,00 · at today's labels", "59% of target") are WP-09. "Why nothing in November" is WP-11. The shorter footer help ("December uses today's labels; it changes as prices, sales and settings change.") is WP-26.

## 7. Plan history card

### WP-31: Card layout and timeline
- Category: wrong structure / wrong style · Severity: high
- Design: `<section id="history" class="ep-card span-12">`, a 12-column internal grid.
  - Left 3 columns: `<h2 class="ep-h3">Plan history</h2>` and `<p class="ep-help">Each recalculation keeps a snapshot. Latest first.</p>`.
  - Right 9 columns: `<ol class="ep-timeline">`. Each item has a 64px right-aligned muted `<time>`, then a pip, then the text. The pip is 9px round with a 2px `--input` border. The `.pip.key` pip (sales, target changes) is filled primary. A vertical connector line joins the items.
- App: `WithdrawalPlanPage.tsx:188-253` has a Card with `<h2 class="text-lg">` and `<ol>` items with `border-b py-2`. There is no help text, no time column, no pips and no connector.
- Fix: rebuild the card as the design's two-column layout with the ep-timeline styles.
- Visual: confirmed

### WP-32: History entry content
- Category: wrong copy / needs backend · Severity: high
- Design entries:
  - "**Prices updated** · plan recalculated. November limit prices € 98,40 (Example S&P 500) and € 61,20 (Example Tech Sector). View snapshot"
  - "**Prices updated** · no change to the suggestion."
  - "**Sale recorded: 24 × Example Health Care Sector @ € 113,49** · plan recalculated, € 1.976,40 left for November. View snapshot"
  - "**Yearly target changed to € 24.000,00** (was € 22.000,00) · plan recalculated."
  - "**Valuation scaling changed** · On price × 0,5 → × 0,75 · plan recalculated."
- App: `WithdrawalPlanPage.tsx:188-209` shows "21 nov 2026 — Daily update · target €24.000,00 · projected year-end €… [label badge ×0,75]".
- Needs backend: `PlanHistoryItem` has only `created_at`, `trigger`, `target`, `projected_year_end`, `withdrawn_so_far`, `portfolio_label`, `multiplier`, `plan_month` and `snapshot_id`. It lacks the event detail: the sale (symbol, shares, price), the previous target, the old and new multiplier with its label, the current-month limit prices per ETF, the amount left for the month, and a "suggestion unchanged" flag. Proposed: a `detail` object per history item (withdrawal module).
- Fix: render the design sentences from the event details. Drop the target/projected/label suffix.
- Visual: confirmed

### WP-33: Trigger wording
- Category: wrong copy · Severity: medium
- Design: "Prices updated", "Sale recorded: …", "Yearly target changed to …", "Valuation scaling changed".
- App: `features/withdrawal/text.ts:27-35` maps `daily` to "Daily update", `target-changed` to "Target changed", `scaling-changed` to "Multipliers changed" and `sale-recorded` to "Sale recorded". The design has no wording for `transactions-changed`, `valuation-settings-changed` or `first-view`.
- Fix: rename to the design wording ("Prices updated", "Yearly target changed", "Valuation scaling changed").
- Visual: confirmed

### WP-34: History date format
- Category: wrong copy · Severity: low
- Design: `<time datetime="2026-11-21">21 nov</time>` (no year).
- App: `WithdrawalPlanPage.tsx:191` uses `formatInstantDate`, which gives "21 nov 2026".
- Fix: show the day and month only (the plan is for one year).
- Visual: confirmed

### WP-35: "View snapshot" link
- Category: missing element / needs backend · Severity: medium
- Design: `<a href="#snapshot">View snapshot</a>` on recalculations.
- App: none.
- Needs backend: there is no endpoint to read one snapshot. Only `GET /api/v1/withdrawal/plan/history` (list) exists. Proposed: `GET /api/v1/withdrawal/plan/history/{snapshot_id}` (withdrawal module). The design does not show what the snapshot view looks like.
- Fix: add the link once a snapshot view exists.
- Visual: confirmed

### WP-36: Paging button
- Category: wrong copy / wrong style · Severity: low
- Design: `<button class="ep-btn ep-btn-ghost ep-btn-sm">Show older changes</button>`, in the timeline column.
- App: `WithdrawalPlanPage.tsx:239-247` has an outline default-size "Load more".
- Fix: change it to a small ghost button labelled "Show older changes".
- Visual: not visible (the app history has only one or two entries, so no paging button is rendered)

### WP-37: "Just now" badge after a sale
- Category: missing element · Severity: low
- Design (`Sale-recorded.dc.html`): the new top entry "Sale recorded: 12 × Example S&P 500 @ € 98,55 · plan recalculated. Example Tech Sector 13 → 12 shares this month; December 59 → 60 shares of Example S&P 500." ends with `<span class="ep-badge ep-badge-info">Just now</span>`.
- App: none.
- Needs backend: the "13 → 12" changes need the diff against the previous snapshot (part of WP-32's `detail`). "Just now" can be worked out from `created_at`.
- Fix: add the info badge on entries created moments ago, and show the share-change text from the detail.
- Visual: confirmed

## 8. Plan outcomes

### WP-38: Section heading
- Category: missing element · Severity: medium
- Design: `<h2 class="ep-h2">Plan outcomes</h2>` with `<p class="ep-help" style="font-size:13px">Is the approach working, and how long will the money last?</p>`, spanning 12 columns above the two panels.
- App: none. The panels follow the history directly (`WithdrawalPlanPage.tsx:308-309`).
- Fix: add the section heading and subline.
- Visual: confirmed

### 8a. Baseline comparison panel

### WP-39: Header and view switch
- Category: wrong style / wrong structure · Severity: medium
- Design: `<h3 class="ep-h3">Baseline comparison</h3>` (14px/600) with the segmented control `<div class="ep-seg"><button aria-pressed="true">Chart</button><button aria-pressed="false">Show as table</button></div>`.
- App: `features/withdrawal/BaselinePanel.tsx:176-185` uses `<h2 class="text-lg">` and a single secondary Button whose label swaps between "Show as table" and "Show as chart".
- Fix: use an h3 at 14px and an ep-seg two-button segmented control.
- Visual: confirmed (a single secondary button; in state-withdrawal-plan-tables.png its label has swapped to "Show as chart", no two-segment control)

### WP-40: Help text
- Category: wrong copy · Severity: low
- Design: "Your actual sales against selling the same total in equal monthly amounts, at each month's first trading-day close, from the same ETFs in the same proportions."
- App: `BaselinePanel.tsx:186-189` says "The same euros sold in equal monthly parts, each at the first trading-day close of the month, against what you did."
- Fix: use the design copy.
- Visual: confirmed

### WP-41: Per-year summary figures
- Category: missing element · Severity: high
- Design: a row of per-year figures. Each has a caption ("2025 · full year" / "2026 · Jan–Nov so far"), a 22px/600 value `<span class="gain">+€ 412,00</span> <span class="gain" style="font-size:16px">+1,8%</span>`, and a sub-line ("more than the baseline" / "partial year").
- App: none.
- API: supported. `totals.difference`, `totals.difference_percent`, `first_month` and `last_month` are on `BaselineYearResponse`.
- Fix: add the per-year summary figures.
- Visual: confirmed

### WP-42: Chart
- Category: wrong structure / wrong style · Severity: high
- Design: an SVG bar chart of the difference against the baseline per year:
  - One bar per year in `var(--chart-5)` (#1f3d63). The year in progress is hatched (pattern of chart-5 on card, outlined).
  - Value labels above the bars ("+€ 412,00", 12px/600).
  - X labels "2025" and "2026 (Jan–Nov)". The Y axis shows € ticks (11px muted) with `--border` gridlines and an `--input` baseline.
  - `<figcaption class="ep-help">Difference in proceeds against the baseline. Hatched: year in progress.</figcaption>`
- App: `features/withdrawal/BaselineChart.tsx:20-42` draws ECharts grouped bars "Actual proceeds" and "Baseline proceeds" with a legend at the top and the default ECharts palette. It has no difference series, no hatching, no value labels and no caption. It is 256px high.
- Fix: chart `totals.difference` per year as a single chart-5 series, hatch partial years, label the values and add the figcaption.
- Visual: confirmed (blue and lime default-palette bars, legend on top, no labels or caption; see also WP-79V for the axis)

### WP-43: Table
- Category: wrong structure / needs backend · Severity: high
- Design: `.ep-table-wrap`, which is shown together with the chart in `Main`. It has one row per year:
  - "Year": "2026" with `<span class="ep-badge ep-badge-secondary">Jan–Nov</span>` when partial.
  - "Avg sale price<br>actual · baseline": "€ 90,48 · <muted>€ 89,71</muted>".
  - "Proceeds<br>actual · baseline".
  - "Difference": "+€ 118,70 +0,9%" in `.gain`.
- App: `BaselinePanel.tsx:131-159` (`YearsTable`, shown only when toggled) has the columns "Year", "Actual proceeds", "Baseline proceeds". There is no average price, no difference and no partial badge.
- Needs backend: `BaselineTotalsResponse` has no year-level `actual_average_price` or `baseline_average_price`; they exist only per symbol. Proposed: add both to the totals (withdrawal module).
- Note: spec 11 decision 9 (`docs/specs/11-plan-outcomes.md:118`) says "average prices are per symbol only", which contradicts this design column. This is a spec 11 point, not D09; the owner decides.
- Fix: use the 4-column year table with the partial badge and gain colouring.
- Visual: confirmed (state-withdrawal-plan-tables.png: a plain 3-column table "Year / Actual proceeds / Baseline proceeds", years in bold, no average prices, no difference, no gain colour, no "Jan–Nov" badge, no table frame or muted header row; the table replaces the chart, while the design shows chart and year table together under the pressed "Chart" segment. See also WP-85V for the 2023 row.)

### WP-44: Extra per-ETF blocks
- Category: extra element · Severity: medium
- Design: not present. The panel shows only the summary figures, the chart, the year table, the footnote and the advice.
- App: `BaselinePanel.tsx:76-129, 215-217` always adds a `YearBlock` per year under the chart, each with:
  - a 7-column per-ETF table (ETF, Actual price, Baseline price, Actual proceeds, Baseline proceeds, Difference, Difference %);
  - a Total row;
  - "Totals cover compared ETFs only; an ETF without closes is left out.";
  - an amber missing-months list (`Flagged`, `text-amber-900`, lines 59-74);
  - an "Earlier years" button (lines 218-227).
- Note: spec 11 (`docs/specs/11-plan-outcomes.md:55`) requires figures "per symbol and in total", which may be why these blocks exist. The owner decides whether to keep a per-ETF view.
- Fix: remove the blocks, or move them behind the year row (the design does not show this).
- Visual: corrected — the per-ETF YearBlocks are always rendered under the chart, one per year (2026 and 2025 in state-withdrawal-plan-after-sale.png), not only behind a toggle; the 7-column table and Total row are visible. In state-withdrawal-plan-tables.png a 2023 block also shows the conditional extras: a per-ETF note "No closes in this range, so no comparison", "Totals cover compared ETFs only; an ETF without closes is left out." and the amber/brown missing-months list naming every month ("Feb: no close stored; Mar: no close stored; …"). "Earlier years" does not appear in any app image.

### WP-45: Footnote
- Category: missing element · Severity: low
- Design: `<p class="ep-help">Sales come from the wallet: recorded here, added by hand or imported. Dividends are left out of both sides.</p>`
- App: none.
- Fix: add the footnote.
- Visual: confirmed

### WP-46: Gain colour
- Category: wrong style/token · Severity: medium
- Design: positive differences use `.gain` (`--gain` #157a3e) in the summary figures and the table.
- App: `BaselinePanel.tsx:50-54, 114-117` uses `formatSignedMoney`/`formatSignedPercent` with no colour.
- Fix: colour positive values gain and negative values loss.
- Visual: confirmed

### WP-47: "No sales yet" empty state
- Category: missing state · Severity: high
- Design (`Outcomes-no-sales.dc.html`): the segmented control is shown with both buttons `disabled`. Below it is `<div class="ep-empty">` with:
  - a 40px muted icon tile (bar-chart icon);
  - **No sales yet**;
  - the paragraph "After your first recorded sale, this compares your average sale price and proceeds with selling the same total in equal monthly amounts at each month's first trading-day close. One row per year; the current year shows the months so far.";
  - `<a class="ep-btn ep-btn-outline">Go to this month's plan</a>`;
  - then the advice box.
- App: `BaselinePanel.tsx:196-198` shows one line, "No sales yet, so there is nothing to compare.". The toggle is hidden (line 180), and the help text from WP-40 is still shown.
- Fix: build the ep-empty block with the icon, title, paragraph and outline button, and show a disabled segmented control.
- Visual: confirmed (empty-withdrawal-plan.png: one line "No sales yet, so there is nothing to compare." under the old help text, no toggle; with a target and earlier-year sales the app shows "2026: no sales yet, so there is nothing to compare." above the chart, desktop-withdrawal-plan.png)

### 8b. Longevity panel

### WP-48: Heading and view switch
- Category: wrong copy / wrong structure · Severity: medium
- Design: `<h3 class="ep-h3">Longevity</h3>` with the ep-seg "Chart | Show as table" control for the projection.
- App: `features/withdrawal/LongevityPanel.tsx:173-175` shows "Portfolio longevity" (`h2 text-lg`). The only toggle belongs to the extra snapshots section (lines 187-191).
- Fix: rename it to "Longevity" (h3) and add the segmented control in the header.
- Visual: confirmed

### WP-49: Result sentence
- Category: wrong style / wrong copy · Severity: medium
- Design: `<p style="font-size:14px">At € 24.000,00 a year, the portfolio is projected to last about <b>19 years</b> (median), <b>13 years</b> (pessimistic, 10th percentile).</p>`. The years are whole numbers and bold.
- App: `LongevityPanel.tsx:43-47` has the same wording but no bold. The years use `formatYears` with one decimal (`lib/format.ts:178-185`), so it reads "19,3 years".
- Fix: bold the year figures and show whole years, as the design does. `ProjectedLifetimeResponse.years` is available, and rounding for display stays a presentation choice.
- Visual: confirmed

### WP-50: Median and pessimistic figure boxes
- Category: missing element / needs backend · Severity: high
- Design: two bordered boxes (12px padding, radius 6px). Each has a caption ("Median" / "Pessimistic (10th percentile)"), a 22px/600 value "19 years" and the sub-line "until about 2045".
- App: none.
- Needs backend (low): "until about <year>" needs an end year. `ProjectedLifetimeResponse` has `months`, `years` and `beyond_horizon`, but no end date. Proposed: `until_year` (withdrawal module), or confirm that the frontend may add months to today.
- Fix: add the two figure boxes.
- Visual: confirmed

### WP-51: Projection chart
- Category: wrong structure / needs backend · Severity: high
- Design: a fan chart of projected portfolio value over time.
  - Y axis "€ 400k / € 200k / € 0". X axis years 2026–2056.
  - A 10th–90th percentile band in `--model-monte-carlo` (#d08a00) at fill-opacity 0.18.
  - The 10th-percentile edge is a dashed 1.5px monte-carlo line. The median is a 2px `--foreground` line.
  - A dashed vertical "Today" marker.
  - Depletion markers: a hollow monte-carlo circle labelled "13 y" and a filled foreground circle labelled "19 y".
- App: `features/withdrawal/LongevityChart.tsx:19-47` draws an ECharts line chart of saved lifetime-years per snapshot year ("Median" and "Pessimistic"), with a "Years" y axis and the default palette. This is a different chart.
- Needs backend: `LongevityResponse` has no value paths. It needs percentile series of the projected portfolio value over time (for example yearly p10, p50 and p90 values) from the simulation. Proposed: `percentiles: [{year, p10, p50, p90}]` on `LongevityResponse` (withdrawal module).
- Fix: build the fan chart from the new series.
- Visual: confirmed

### WP-52: Series legend
- Category: missing element · Severity: medium
- Design: `.ep-chart-legend` toggle chips (`aria-pressed`): "Median" (foreground line swatch) and "10th–90th percentile" (monte-carlo swatch at 20% fill).
- App: none. The ECharts legend in `LongevityChart.tsx:23` belongs to the other chart.
- Fix: add the toggle legend chips.
- Visual: confirmed

### WP-53: Extra "Lifetime at each year's saved target" section
- Category: extra element · Severity: medium
- Design: not present in any artboard.
- App: `LongevityPanel.tsx:185-223` has an h3 "Lifetime at each year's saved target" with a Show as table/chart button, the snapshots chart (`LongevityChart`) or `SnapshotsTable` (Year, Target, Median, Pessimistic), "No yearly snapshots yet." and an "Earlier years" button.
- Fix: remove it from this panel (the owner decides where the yearly snapshots go, if anywhere).
- Visual: confirmed (state-withdrawal-plan-tables.png shows the extra section switched to its table, "Year / Target / Median / Pessimistic" with "2026 · € 24.000,00 · 5,7 years · 5,7 years", and a "Show as chart" button; nothing like it in the design)

### WP-54: What-if control
- Category: wrong copy / wrong structure · Severity: medium
- Design: `<label>Try another yearly target</label>` and an `.ep-adorn` field with a "€" prefix and a right-aligned input prefilled with the current target ("24.000,00"). Next to it is `<button class="ep-btn ep-btn-outline">Project</button>`. Under it: `<p class="ep-help">Doesn't change your plan or settings.</p>`.
- App: `LongevityPanel.tsx:78-121` has the label "What-if yearly target (€)", an empty 160px input and a secondary "Try target" button. It adds a "Use saved target" outline button and an amber "What-if, not saved." line (line 48). There is no help text.
- Fix: use the design label, € adornment, prefill with `target`, an outline "Project" button and the help line. Whether to keep "Use saved target" is for the owner (not in the design).
- Visual: confirmed (desktop: empty 160px input, secondary "Try target". state-withdrawal-plan-what-if.png: the input shows the raw "30000", left-aligned, no € adornment and no thousands separator or decimals (design: "€" prefix, right-aligned "24.000,00"); an outline "Use saved target" button appears beside "Try target"; the amber "What-if, not saved." line sits between the result sentence and the assumptions; there is no "Doesn't change your plan or settings." help line.)

### WP-55: Assumptions line
- Category: wrong copy / needs backend · Severity: medium
- Design: `<p class="ep-small ep-muted" style="padding-top:10px;border-top:1px solid var(--border)"><b>Assumptions:</b> 10.000 simulated paths over the Max period (combined portfolio value, 2006–2026), seeded · € 2.000,00 withdrawn monthly · current holdings € 182.410,37 · 50-year horizon · no inflation adjustment.</p>`
- App: `LongevityPanel.tsx:49-62` says "10.000 simulated paths over the Max period of price history, from <date> to <date>, with a 50-year horizon. Annual drift x%, volatility y%." It has no "Assumptions:" label, no divider and different wording.
- Needs backend: `LongevityResponse` lacks the current holdings value, the monthly withdrawal, the seeded flag and the inflation-adjustment flag. Proposed: `holdings_value`, `monthly_withdrawal`, `seeded`, `inflation_adjusted` (withdrawal module).
- Fix: use the design sentence with years only, the bold label and the top border.
- Visual: confirmed

### WP-56: Drift and volatility text
- Category: extra element · Severity: low
- Design: no drift or volatility text.
- App: `LongevityPanel.tsx:54-60` shows "Annual drift …, volatility …".
- Fix: remove it.
- Visual: confirmed

## 9. Record sale sheet (`Record-sale.dc.html`)

### WP-57: Sheet title and help
- Category: wrong copy · Severity: high
- Design: `<h2 class="ep-h2">Record sale</h2>` and `<p class="ep-help" style="font-size:13px">Prefilled from the November plan. Change what differs from your broker's fill.</p>`.
- App: `features/wallet/TransactionFormSheet.tsx:251-253` shows "Add transaction" (mode `add`, from `WithdrawalPlanPage.tsx:311-317`). There is no help line.
- Fix: add a title and description override for the record-sale use ("Record sale", "Prefilled from the <Month> plan. …").
- Visual: confirmed

### WP-58: Sheet head, body and foot
- Category: missing element / wrong style · Severity: medium
- Design:
  - `.ep-sheet-head` (24px 24px 16px, bottom border) with a ghost icon close button (X, `aria-label="Close"`).
  - `.ep-sheet-body` (24px, 16px gap).
  - `.ep-sheet-foot` (top border, right-aligned buttons).
  - The sheet is 480px wide on `--popover` with `--shadow-lg`. The scrim is `--overlay` (rgba(15,23,32,.40)).
- App: `TransactionFormSheet.tsx:240-295` is one padded form (`max-w-md` = 448px, `p-6`) on `bg-black/40`. There is no close X, and no head or foot dividers.
- Fix: add the head with a close icon button and the bordered footer, and use a width of 480px.
- Visual: confirmed

### WP-59: Suggestion summary box
- Category: missing element · Severity: high
- Design: a box (12px padding, radius 6px, `--muted`, 13px): "<muted>Suggested:</muted> sell **12 shares** at limit **€ 98,40** <muted>≈ € 1.180,80</muted>", then `.ep-advice.ep-advice-inline` "Estimates based on historical prices, not investment advice."
- App: none.
- API: supported. `SuggestedSaleResponse.shares`, `limit_price` and `amount` are already passed to `useRecordSale`.
- Fix: render the suggestion box at the top of the form.
- Visual: confirmed

### WP-60: Extra Type field
- Category: extra element · Severity: medium
- Design: no Type field.
- App: `TransactionFormSheet.tsx:259-264` shows a disabled "Type" select showing "Sell".
- Fix: hide Type when `lockedType` is set for record sale.
- Visual: confirmed

### WP-61: Field order, layout and labels
- Category: wrong structure / wrong copy · Severity: medium
- Design: "Symbol" (full width). Then "Shares" and "Price per share" side by side. Then "Date" and "Fees" side by side.
- App: `TransactionFormSheet.tsx:265-277` stacks "Date", "Symbol", "Quantity", "Price" and "Fees" in a single column.
- Fix: use the design order, the 2-column rows and the labels "Shares" and "Price per share".
- Visual: confirmed

### WP-62: Symbol option text
- Category: wrong copy · Severity: low
- Design: `<option>Example S&P 500 UCITS ETF (Acc) · XS0000FAKE01</option>`.
- App: `TransactionFormSheet.tsx:270` uses `s.name` only.
- API: supported (`SymbolView.isin`).
- Fix: show "Name · ISIN".
- Visual: confirmed

### WP-63: Field help texts
- Category: missing element · Severity: medium
- Design:
  - Shares: `<p class="ep-help">Suggested 12. You hold 120.</p>`.
  - Price: "The limit price. Enter the actual fill price if it differs."
  - Fees: "Broker costs for this order."
- App: no hints on these fields. `FormField` supports `hint` (`components/FormField.tsx:27-31`).
- API: "You hold N" can come from `GET` holdings (`HoldingResponse.shares`, portfolio module). No new backend is needed, but the sheet must fetch it.
- Fix: pass the three hints, with the suggested and held shares.
- Visual: confirmed

### WP-64: Euro adornments and right-aligned numbers
- Category: wrong style/token · Severity: low
- Design: Price and Fees use `.ep-adorn` with a "€" prefix. Numeric inputs are `.ep-input.num`, which sets `text-align: right`. Fees is prefilled "0,00".
- App: plain inputs, left-aligned (`components/ui/input.tsx:10`). Fees starts empty (`useRecordSale.ts:62-69` sets no fees).
- Fix: add the € adornment, right-align the numeric inputs and prefill fees with 0.
- Visual: confirmed

### WP-65: Date field display
- Category: wrong style · Severity: low
- Design: `<input id="dt" class="ep-input num" value="21 nov 2026">`.
- App: `TransactionFormSheet.tsx:265` uses `type="date"`, which shows the browser's native date format ("28/11/2026", left-aligned, calendar glyph).
- Fix: confirm the date picker presentation against D00. The design shows "d mmm yyyy".
- Visual: corrected — the native picker shows "28/11/2026" (dd/mm/yyyy, slash separators) with a calendar glyph, left-aligned, and is focused with the day segment highlighted when the sheet opens (state-withdrawal-record-sale.png); design shows right-aligned "21 nov 2026" (withdrawal--Record-sale.png).

### WP-66: Footnote under the fields
- Category: missing element · Severity: low
- Design: `<p class="ep-help" style="padding-top:12px;border-top:1px solid var(--border)">Saved as a sell transaction in your wallet. Net proceeds after fees count toward your yearly target, and the plan recalculates.</p>`
- App: none.
- Fix: add the footnote.
- Visual: confirmed

### WP-67: Extra amount preview
- Category: extra element · Severity: low
- Design: no amount preview.
- App: `TransactionFormSheet.tsx:278-283` shows "Amount <preview>".
- Fix: hide it in record-sale mode (or keep it if the owner wants it).
- Visual: confirmed

### WP-68: Footer buttons
- Category: wrong copy / wrong style · Severity: medium
- Design: `<a class="ep-btn ep-btn-outline">Cancel</a>` and `<a class="ep-btn ep-btn-default"><svg check/>Record sale</a>`.
- App: `TransactionFormSheet.tsx:287-294` has "Cancel" and "Save" with no icon.
- Fix: label the submit button "Record sale" with a check icon in record-sale mode.
- Visual: confirmed

## 10. Record sale sheet: oversell error (`Record-sale-error.dc.html`)

### WP-69: Oversell error position and copy
- Category: wrong structure / wrong copy · Severity: high
- Design: the error is inline under the Shares field. The input has `aria-invalid="true" aria-describedby="sh-err"`, followed by `<p id="sh-err" class="ep-error"><svg alert-circle/>You hold 40 shares; you can't sell 55.</p>` (12px, `--status-error-text`, icon). It replaces the "Suggested … You hold …" hint. The submit button stays enabled.
- App: `TransactionFormSheet.tsx:28-32, 254-258` shows a form-level `<p role="alert" class="text-sm text-destructive">` at the top of the form, with `oversellMessage` (`features/wallet/refusals.ts:10`): "You hold 40 shares on 21 nov 2026; you can't sell 55." The date is added, there is no icon, and the Shares input is not marked invalid.
- API: supported (`OversellProblem.held`, `requested`, `trade_date`; type `negative-holding`).
- Note: D09 agrees with the design ("an error 'You hold 40 shares; you can't sell 55'"). The app's sentence comes from D05's wallet wording.
- Fix: in record-sale mode, map `negative-holding` onto the Shares field error with the icon, and use the design sentence without the date.
- Visual: confirmed

## 11. Sale recorded (`Sale-recorded.dc.html`)

### WP-70: Toast
- Category: wrong structure / wrong style · Severity: high
- Design: `<div role="status" aria-live="polite" class="ep-toast" style="position:absolute;right:32px;bottom:32px">` (356px wide, popover background, border, radius 8px, `--shadow-md`). It holds:
  - a success check-circle icon (`--status-success`);
  - **Sale recorded. Plan updated.**;
  - a muted "12 × Example S&P 500 UCITS ETF (Acc) added to your wallet as a sell transaction.";
  - a "View in wallet" link;
  - a ghost icon Dismiss (X) button.
- App: `WithdrawalPlanPage.tsx:295-299` shows `<p role="status" class="mb-4 rounded-md border bg-card p-3 text-sm">` inline at the top of the page, containing only the sentence from `useRecordSale.ts:40-44`. There is no icon, no detail line, no link and no dismiss button.
- API: the shares and symbol are known from the submitted body. No backend change is needed.
- Fix: show a bottom-right toast with the icon, title, detail, wallet link and dismiss button.
- Visual: confirmed

### WP-71: "was N" badge on changed suggestions
- Category: missing element / needs backend · Severity: low
- Design: `<td class="r num">12 <span class="ep-badge ep-badge-info" title="Was 13 before the plan updated">was 13</span></td>`.
- App: none.
- Needs backend: the previous suggestion per line (or a diff against the previous snapshot) is not in `PlanMonthResponse`. Proposed: `previous_shares` on `SuggestedSaleResponse` (withdrawal module).
- Fix: show the info badge when the share count changed after a recalculation.
- Visual: confirmed

The recorded row that appears after a sale ("XS0000FAKE01 · sold 21 nov", "€ 98,55 fill", "€ 1.181,60 net", Recorded badge, View in wallet) is WP-21. The updated "− recorded (3 and 21 nov)" line is WP-11.

## 12. No yearly target (`Plan-empty.dc.html`)

### WP-72: Empty state card
- Category: wrong structure / wrong copy · Severity: high
- Design: `<section class="ep-card span-12"><div class="ep-empty" style="padding:64px 24px">` containing:
  - a 40px muted calendar icon tile;
  - `<h2 class="ep-h2">Set a yearly withdrawal target to get a plan</h2>` (no full stop);
  - `<p>The plan spreads your yearly target over the months left in the year, scales each month by valuation and suggests which ETFs to sell, how many shares and at what limit price.</p>`;
  - `<a class="ep-btn ep-btn-default">Set yearly target</a>`;
  - `<p class="ep-small">Opens Settings › Withdrawal. You can change the target any time.</p>`.
  - Everything is centred.
- App: `WithdrawalPlanPage.tsx:255-268` shows a left-aligned Card with `<p class="font-medium">Set a yearly withdrawal target to get a plan.</p>` and an underlined text link "Set a target in Settings". There is no icon, no explanation and no button.
- Fix: build the ep-empty block as designed, with a primary "Set yearly target" button linking to `SETTINGS_LINK`.
- Visual: confirmed

### WP-73: Panels shown in the no-target state
- Category: extra element · Severity: medium
- Design: the empty card is the only thing below the header.
- App: `WithdrawalPlanPage.tsx:308-309, 319` renders `BaselinePanel`, `LongevityPanel` and the page-level advice whenever `plan` exists, including `status === "no-target"`.
- Fix: render the outcome panels and the advice only when `status === "ok"`.
- Visual: confirmed (empty-withdrawal-plan.png shows Baseline, Longevity with "Set a yearly target to see how long the portfolio lasts.", the what-if field, "Lifetime at each year's saved target / No yearly snapshots yet." and the page advice under the no-target card)

## 13. Tokens and shared components

### WP-74: Design tokens
- Category: wrong style/token · Severity: high
- Design (`tokens.css`):
  - `--font-sans: "IBM Plex Sans"`, `--font-mono: "IBM Plex Mono"`.
  - `--background:#f6f7f9`, `--foreground:#17212b`, `--primary:#1f3d63`, `--muted:#eff2f5`, `--muted-foreground:#57636f`, `--border:#dde2e8`, `--input:#8b96a3`.
  - `--valuation-overpriced:#1d7a45` / `-subtle:#e3f3e9` / `-text:#135e33`.
  - `--valuation-on-price:#6b7682`.
  - `--valuation-underpriced:#3b6694` (blue) / `-subtle:#e6eef7`.
  - `--model-monte-carlo:#d08a00`, `--chart-5:#1f3d63`, `--chart-zoom:#c9d1da`, `--target-source-subtle:#e9eef5`.
  - `--status-info-*`, `--status-success-*`, `--status-error-*`.
  - `--gain:#157a3e`, `--overlay`, and `--radius-lg: 8px` for cards.
- App: `index.css:11-57` uses a different palette:
  - `--font-ui: "Inter"`; there is no mono font.
  - Different oklch values for primary, muted and so on.
  - `--label-underpriced: oklch(0.65 0.13 70)` is amber, not blue.
  - `--series-monte-carlo: oklch(0.58 0.14 300)` is purple, not amber.
  - There are no subtle/text valuation tokens, no `--status-*-subtle/-text/-border`, no `--target-source-subtle`, no `--chart-zoom` and no `--overlay`.
- Fix: replace the `:root` tokens with the D00 `tokens.css` values and expose them to Tailwind. This is probably shared with other slices.
- Visual: confirmed (Inter vs IBM Plex Sans is visible throughout; app primary is a teal blue on the Record sale buttons vs the design's navy; the mono ISIN font is absent)

### WP-75: Valuation label badge
- Category: wrong style/token · Severity: high
- Design: `.ep-val`, 24px high, radius 4px, 13px/500, with a filled subtle background (`--valuation-*-subtle`) and `--valuation-*-text` colour. A shape marker comes first: a rotated square (diamond) for Overpriced, a dot for On price and a ring for Underpriced. An optional `<span class="score">+47</span>` follows at weight 400.
- App: `features/valuation/ValuationLabelBadge.tsx:6-30` is an outlined, transparent badge (`border-label-* text-label-*`, `text-sm`) with no marker shape and no score slot.
- Fix: restyle it to ep-val with the shape markers and an optional `score` prop. This is shared with other slices.
- Visual: confirmed (outlined transparent green "Overpriced" chips with no marker or score, desktop-withdrawal-plan.png)

### WP-76: Card style
- Category: wrong style/token · Severity: low
- Design: `.ep-card` has radius `--radius-lg` (8px), `--shadow-sm` and 20px padding on these panels.
- App: `components/ui/card.tsx:9` uses `rounded-xl` (12px with `--radius: .5rem`), `py-6`, and `CardContent` `px-6` (24px).
- Fix: use an 8px radius and 20px padding.
- Visual: confirmed

### WP-77: Badge variants
- Category: wrong style/token · Severity: low
- Design: `.ep-badge`, 22px high, radius 4px, 12px/500. The variants are `info`, `success`, `outline` (card background, `--border`) and `secondary`.
- App: `components/ui/badge.tsx:6-16` has radius-md and only the variants default, secondary, destructive and outline. There is no info or success variant.
- Fix: add info and success variants and match the size and radius.
- Visual: not visible (no info/success/outline badge is rendered by the app on this page; "This month" is plain text, see WP-16)

### WP-78: Multiplier format
- Category: wrong copy · Severity: low
- Design: "× 0,75" and "× 1,5", with a space after the sign.
- App: `lib/format.ts:176` produces `×0,75`.
- Fix: add the space (check D00 for the global rule first).
- Visual: confirmed

## 14. Found in the visual check

### WP-79V: Chart axis labels unformatted, en-US separators, no euro
- Category: wrong copy / wrong style · Severity: medium
- Images: `withdrawal--Main.png` vs `desktop-withdrawal-plan.png`, `state-withdrawal-plan-after-sale.png`.
- Design: Baseline y ticks read "€ 0 / € 250 / € 500" (11px muted); Longevity ticks "€ 0 / € 200k / € 400k".
- App: Baseline y axis reads "0 … 1,200" and "0 … 12,000": bare numbers with a comma thousands separator (ECharts' en-US default), no €. `features/withdrawal/BaselineChart.tsx:29` sets `yAxis: { type: "value" }` with no `axisLabel.formatter`. The Longevity chart axis is "Years" 0–7 (`LongevityChart.tsx`), a different chart (WP-51).
- Fix: format axis labels with the app's nl/€ money formatter (compact "€ 200k" for the fan chart).
- Visual: new

### WP-80V: Record-sale Shares prefilled with six decimals
- Category: wrong copy · Severity: medium
- Images: `withdrawal--Record-sale.png` vs `state-withdrawal-record-sale.png`.
- Design: Shares shows "12" (whole shares).
- App: the Quantity field shows "200,000000". `features/withdrawal/useRecordSale.ts:66` passes the raw API string `sale.shares`, and `features/wallet/TransactionFormSheet.tsx:193` only swaps "." for "," (`lib/decimal.ts:43`).
- Fix: prefill with the display form of the share count (trailing zeros dropped, as `formatShares` does) while keeping the parse exact.
- Visual: new

### WP-81V: Signed money format puts the sign after the euro
- Category: wrong copy · Severity: low
- Images: `withdrawal--Main.png` vs `state-withdrawal-plan-after-sale.png`.
- Design: "+€ 412,00", "+€ 118,70" in the summary figures, chart labels and year table.
- App: "€ +316,46", "€ +100,00" (`lib/format.ts:42-61`, `formatSignedMoney`, whose comment cites D00: "€ +900,00").
- Note: D09's artboards and the D00 rule quoted in the code disagree; the owner decides which wins.
- Fix: align with whichever rule the owner confirms.
- Visual: new

### WP-82V: Baseline year sub-heading wording
- Category: wrong copy · Severity: low
- Images: `withdrawal--Main.png` vs `state-withdrawal-plan-after-sale.png`.
- Design: caption "2026 · Jan–Nov so far" / "2025 · full year"; in the table a secondary badge "Jan–Nov" on partial years.
- App: "2026 Nov to Nov 2026 (so far)" and "2025 Feb to Dec 2025" (`features/withdrawal/BaselinePanel.tsx:81-86`), which repeats the year, reads oddly for a one-month range and uses "to" instead of an en dash.
- Fix: use "Mon–Mon" with an en dash, "so far" / "full year", no repeated year (this belongs to the extra YearBlock of WP-44 if that stays).
- Visual: new

### WP-83V: Mixed price precision in the baseline per-ETF table
- Category: wrong style · Severity: low
- Images: `withdrawal--Main.png` vs `state-withdrawal-plan-after-sale.png`.
- Design: average sale prices at 2 dp ("€ 90,48 · € 89,71").
- App: "Actual price € 54,64" next to "Baseline price € 53,0577" in the same row (`features/withdrawal/BaselinePanel.tsx:40-43`, `formatPrice` keeps up to 4 dp).
- Fix: show average prices at one consistent precision (design: 2 dp).
- Visual: new

### WP-84V: Native select styling in the Record sale sheet
- Category: wrong style/token · Severity: low
- Images: `withdrawal--Record-sale.png` vs `state-withdrawal-record-sale.png`.
- Design: the Symbol select is an `.ep-input` box (40px, `--input` border) with a custom chevron icon.
- App: Type and Symbol use the browser's native select arrow; the disabled Type select is greyed out (`features/wallet/TransactionFormSheet.tsx:63`, shared select class with `disabled:opacity-50`).
- Fix: use the DS select styling with the chevron icon (Type disappears with WP-60).
- Visual: new

### WP-85V: Year table shows a year with no comparison as € 0,00
- Category: wrong copy · Severity: low
- Images: `withdrawal--Main.png` vs `state-withdrawal-plan-tables.png`.
- Design: the year table lists only years with figures; every cell carries a real amount (the design defines no no-comparison year).
- App: the 2023 row reads "€ 0,00 / € 0,00" although the 2023 block below shows € 441,00 actual proceeds for an ETF without closes; the 2023 Total row shows Difference "€ 0,00" next to Difference % "—". `features/withdrawal/BaselinePanel.tsx:131-159` (`YearsTable`) and `:104-118` (Total row) format `totals.*` with `formatMoney` and no dash for a year whose `compared_symbol_ids` is empty.
- Fix: show "—" (or leave the year out) when no ETF was compared in that year, and use the same dash for the Total difference as for the percentage.
- Visual: new

---

## Could not verify
- Loading and error states: no artboard shows them. The app shows "Loading plan…", "Could not load the plan." and similar text lines (`WithdrawalPlanPage.tsx:289-294`, panel equivalents). The DS has `.ep-skel` skeletons, but nothing in D09 says to use them.
- Dark theme: not defined. `tokens.css`, `tokens.json` and `bundle.css` contain no dark tokens.
- Phone width: not defined. Every artboard is 1440px wide, and D09 calls the app "desktop-only".
- The content of "Show as table" for the Longevity fan chart: the control exists, but no artboard shows the table. (The app's only Longevity table is the extra snapshots table of WP-53, captured in state-withdrawal-plan-tables.png.)
- The content of the "View snapshot" view and the expanded "Show past months" rows: links and toggles only.
- The "plan pending" message after a sale ("Sale recorded. The plan will update shortly.", `useRecordSale.ts:41-43`): not designed.
- The baseline "<year>: no sales yet" line when the current year has no sales but earlier years do (`BaselinePanel.tsx:199-201`): not designed.
- The baseline missing-closes and no-closes notes and the longevity `no-history` state (`LongevityPanel.tsx:27-31`): not designed.
- The Dashboard tile versions (`PlanTiles.tsx`): left to the D02 audit as instructed. The design note says the Dashboard's Record sale opens this same sheet, so WP-57 to WP-69 apply there too.
- The sidebar and shell in the artboards: not audited here (shell slice).
- Tooltips: the design shows no chart tooltips, so the app's ECharts axis tooltips (`BaselineChart.tsx:24-27`, `LongevityChart.tsx:24-36`) were not compared.
