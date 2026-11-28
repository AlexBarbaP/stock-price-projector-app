# 09 Symbol valuation: design-conformance audit

## Visual check

Images compared (design `designshots/` vs app `shots/`, app at 1440px with fake data):
- `valuation--Main.png` (3-month window, 3Y) vs `desktop-symbol-fake-growth-fund.png`, `state-valuation-short-window.png` (both 1-month window, 1Y) and `desktop-symbol-fake-steady-fund.png`, `desktop-symbol-fake-world-fund.png` (same layout, other data).
- `valuation--Symbol-long-window.png` (1 year, Technical indicators gives no targets) vs `state-valuation-long-window.png` (5 years, Max; Technical indicators gives no targets).
- `state-loading-symbol.png` is the first load; the design has no frame for it (its recalculating frame is a different state). `phone-symbol-fake-world-fund.png` is out of scope (the design is desktop only); it shows the comparison table squeezed and headers overlapping ("HighScore", "HitMedian") at phone width, noted only.

Results for the 69 existing findings: **48 confirmed**, **18 not visible**, **3 corrected** (VA-41 severity and detail, VA-54 n/a lands under Samples, VA-59 name indent), **0 removed**. **5 new findings** (VA-70V to VA-74V).

Design states with no app image, so their findings stay source-only: **fallback** (`valuation--Symbol-fallback.png`: VA-16, VA-32, the "· your default model" part of VA-53), **too few data** (`valuation--Symbol-too-few-data.png`: VA-15, VA-63, the "You chose / Use 1Y" part of VA-12), **not enough history** (`valuation--Symbol-not-enough-history.png`: VA-55), **recalculating** (`valuation--Symbol-recalculating.png`: VA-13, VA-66) and **stale** (no image either side: VA-17, stale part of VA-18). The table view ("Show as table", VA-45) and all tooltips/attributes are not in any image.

## Scope

Design: https://claude.ai/artifact/EHXoBTMWeQpKo8RCKj9hhA (version 1795880891-6a3d). All seven frames are one component, `project/Main.dc.html`, rendered with a `variant` prop (`short`, `long`, `fallback`, `fewdata`, `nohistory`, `recalculating`, `stale`). The other `Symbol-*.dc.html` files only do `<dc-import name="Main" variant="...">`. Below, "Main" means `project/Main.dc.html`, and `[variant]` gives the frame. Classes resolve through `project/ds/etf-planner/bundle.css` and `tokens.css`.

Code paths are relative to `frontend/src/`. Abbreviations: VS = `features/valuation/ValuationSection.tsx`, VSum = `ValuationSummary.tsx`, VC = `ValuationControls.tsx`, PC = `ProjectionChart.tsx`, BT = `BandsTable.tsx`, CT = `ComparisonTable.tsx`, VLB = `ValuationLabelBadge.tsx`, SP = `features/marketdata/SymbolPage.tsx`.

The app name is excluded on purpose ("ETF Sell Planner" in the design, "Stock Price Projector" in the app). Sample values are not compared.

---

## A. Page structure (Symbol page)

### VA-01: The D04 price chart is still on the page
- Category: extra element. Severity: high
- Design: Main canvas note `s1`: "D04's chart range presets are replaced by the Analysis period control, because the chart now shows exactly the analysis period plus the sell window". The layout note gives the order as "header, controls, summary strip (gauge + limit price), chart, comparison table with accuracy, advice notice". There is only one chart (the `Price and targets` card, Main l.141).
- App: SP:140-144 renders the D04 `<PriceChart>` (with its own 1Y/5Y/Max range presets, `PriceChart.tsx:22-24,96-104`) above `<ValuationSection>` (SP:146). The page has two charts.
- Fix: When the valuation section is shown, drop `PriceChart` from SymbolPage. The projection chart is the only chart.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: the D04 chart with 1Y/5Y/Max and a "Table view" button sits between the header and the controls; the page has two charts).

### VA-02: The sections are not cards and do not follow the design's grouping
- Category: wrong structure. Severity: high
- Design: Main l.57 `section.ep-card` "Valuation inputs" (padding 16px 20px). Then l.86 `div.ep-grid` with two cards, `span-5` "Valuation score" (l.88) and `span-7` "Suggested limit sell price" (l.110). Then card "Price and targets" (l.141), card "Model comparison" (l.226), and a standalone `.ep-advice` (l.300). `.ep-card` = card background, 1px `--border`, radius 8px, `--shadow-sm`. Page gap is 24px (`.ep-content`).
- App: VS:61 is a plain `flex flex-col gap-6`. The controls are a bare `<section>` (VC:43). The summary is one bordered box holding gauge and limit together (VSum:59-62, `rounded-lg border bg-card p-4`). The chart is a bare `<section>` (VS:103). The comparison table is a bare `<table>` (CT:57). There are no headings.
- Fix: Wrap each block in a card as in Main. Split the summary into a 5/7 grid of two cards.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: no card borders around controls, chart or table; gauge and limit price share one bordered box with a large empty right half).

### VA-03: The chart and comparison cards have no headings or help lines
- Category: missing element. Severity: medium
- Design: Main l.143 `<h2 class="ep-h3">Price and targets</h2>` with help `chartHelp` = "Daily close over the {period} analysis period. Bands run from today to {endDate}, the end of the {winPhrase} sell window." Main l.228 `<h2 class="ep-h3">Model comparison</h2>` with help `tableHelp` = "Targets on {endDate} for a {winPhrase} sell window, learned from the {period} analysis period. Accuracy tests the same models on past {winPhrase} windows in that period."
- App: VS:103 uses an `aria-label="Projection chart"` and has no visible heading. CT has no heading or help. Neither text exists anywhere.
- Fix: Add both headings and help texts. The data comes from `period`, `window` and `window_end` in ProjectionResponse.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: no "Price and targets" / "Model comparison" headings or help lines).

### VA-04: The advice notice style and placement
- Category: wrong style/token. Severity: low
- Design: `.ep-advice` (Main l.128, 136, 300): a box with `--muted` background, `--muted-foreground` text, 12px, radius 6px, padding 8px 12px and a 14px info-circle icon. It appears inside the limit-price card (l.128) and again at the bottom of the page (l.300). It stays visible while the page recalculates (l.136).
- App: VS:156 renders `<p className="text-sm text-muted-foreground">` only at the bottom, with no box or icon. The text itself matches (`labels.ts:61`).
- Fix: Render it as the `.ep-advice` notice with its icon, inside the limit card and at the page bottom.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: plain muted text at the bottom only, no grey box, no icon, nothing in the limit area).

### VA-05: Header meta row and quote layout (affects every frame)
- Category: wrong structure. Severity: medium (may overlap the D04 header audit)
- Design: Main l.45-50 `.ep-pagehead`:
  - Breadcrumb "Symbols / Symbol".
  - `h1.ep-h1` (24px).
  - One meta line: `ISIN` in mono · `XETRA · EXSP` · `EUR` · quote `<b>` 16px 600 · "(delayed)" · data-age chip, all in one 13px muted row.
- App: SP:88-107 has no breadcrumb and no currency. The ISIN is not in mono. The quote sits on its own line at `text-3xl` (30px).
- Fix: Follow Main's pagehead: breadcrumb, single meta row with currency, quote at 16px/600 inline. Defer to the D04 audit if it owns this.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: no breadcrumb, no EUR, ISIN in the sans font, quote large on its own line).

---

## B. Controls card ("Valuation inputs")

### VA-06: The window unit is a select; the design uses a segmented control
- Category: wrong structure. Severity: medium
- Design: Main l.62 `div.ep-seg` with three `button aria-pressed` items: "weeks", "months", "years".
- App: VC:58-71 uses a native `<select aria-label="Window unit">`.
- Fix: Replace the select with a three-button segmented control (`.ep-seg` styling).
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: native "months" select with chevron).

### VA-07: Extra sell-window preset buttons
- Category: extra element. Severity: medium
- Design: Main l.59-65. The "Sell within" field has only the number input, the unit segment and the "ends {endDate}" text. There are no presets.
- App: VC:72-86 renders `WINDOW_PRESETS` 1M/3M/6M/1Y/2Y/5Y (`labels.ts:10-17`) as outline buttons.
- Fix: Remove the window presets.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: 1M 3M 6M 1Y 2Y 5Y buttons after the unit select).

### VA-08: "ends {date}" and the field help are missing
- Category: missing element. Severity: medium
- Design: Main l.63 `<span class="ep-small ep-muted">ends <b class="num">{{endDate}}</b></span>`. Main l.65 `<p class="ep-help">Counted from today. Targets apply to the end date.</p>`.
- App: VC has neither.
- Fix: Show "ends {formatDate(window_end)}" next to the unit and add the help line. `window_end` is in ProjectionResponse.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: no "ends …" text and no "Counted from today…" help).

### VA-09: Default sell window is 1 month; the design shows 3 months
- Category: wrong copy (default). Severity: medium
- Design: Main frame (a) variant `short`: `winNum: 3, unit: 'm'`. Canvas title "(a) 3-month window, 3Y, all four models". D08 prompt: "'Sell within' number + weeks/months/years (e.g. 3 months)".
- App: VS:32 `useState<SellWindow>({ amount: 1, unit: "months" })`.
- Fix: Default to 3 months.
- Visual: confirmed (Main shows 3 months; desktop-symbol-fake-growth-fund.png opens on 1 month).

### VA-10: The number input type and width
- Category: wrong style/token. Severity: low
- Design: Main l.61 `input.ep-input.num`, width 72px, `inputmode="numeric"` (text input), aria-label "Number of weeks, months or years". The visible label "Sell within" names the group (`role="group" aria-labelledby`).
- App: VC:49-57 uses `type="number"` with spinner, `w-20` (80px), and is labelled by "Sell within".
- Fix: Use a text input with `inputMode="numeric"`, 72px, labelled as in Main.
- Visual: confirmed (Main vs state-valuation-long-window.png: the app input shows the number spinner arrows; wider than the design's 72px).

### VA-11: The analysis period is outline/default buttons, not a segmented control, and has no suggested dot
- Category: wrong style/token. Severity: medium
- Design: Main l.68-69 `div.ep-seg` with buttons 6M 1Y 3Y 5Y 10Y Max Custom. The pressed button gets a card background with an outline (`.ep-seg button[aria-pressed=true]`). The suggested preset gets `data-suggested="true"`, which draws a 5px `--status-info` dot top-right (`.ep-seg button[data-suggested="true"]::after`), and `aria-label="3Y (suggested)"`.
- App: VC:94-115 uses separate `Button`s, with `variant="default"` (solid primary) for the pressed one and outline for the rest. Nothing marks the suggested preset.
- Fix: Render as `.ep-seg`, mark the suggested preset with the info dot and "(suggested)" aria-label.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: separate buttons, pressed one solid dark blue, no suggested dot).

### VA-12: The period hint is incomplete: no "You chose", no "Use {suggested}" action, no dot
- Category: missing element. Severity: medium
- Design: Main l.71 `p.ep-help` has a 5px `--status-info` dot, then `hint`, then a link button when overridden. `hint` = "Suggested for a {winPhrase} window: {suggested}" plus ". You chose {period}." when overridden, and the button reads "Use {suggested}" (`useSuggested`).
- App: VC:116-120 shows only "Suggested for a {n}-{unit} window: {suggested}", with no dot, no "You chose …" and no "Use …" button. The app does track the override (`choice !== null`).
- Fix: Add the dot, the "You chose X." suffix and a "Use X" link button that resets `choice` to null.
- Visual: confirmed for the missing dot (Main vs desktop-symbol-fake-growth-fund.png). The "You chose …" / "Use …" part is shown in design too-few-data and not-enough-history; no app image has an override, so that part is source-only.

### VA-13: There is no "Updating…" status text while recalculating
- Category: missing state. Severity: medium
- Design: Main l.73-75 [recalculating]: `<p class="ep-small ep-muted" role="status" style="margin: 26px 0 0 auto">Updating targets, score and accuracy for {period}…</p>`, right-aligned in the controls card.
- App: VS:96-99 shows only skeletons. No status text exists.
- Fix: When `projection.isPlaceholderData`, show the status text right-aligned in the controls card.
- Visual: not visible (design recalculating has no app counterpart).

### VA-14: Custom period date inputs (cannot compare)
- Category: n/a. Severity: n/a
- Design: "Custom" is only a segment button (Main l.69). No frame shows the custom date entry.
- App: VC:121-138 shows From/To date inputs with an Apply button.
- Fix: None. The design does not specify this; listed under "could not verify".
- Visual: not visible (the app's Custom button is visible, the From/To inputs are not).

---

## C. Warnings and notices

### VA-15: The too-few-data warning is a plain amber list item, not the designed alert inside the controls card
- Category: wrong structure / wrong copy. Severity: high
- Design: Main l.77-79 [fewdata] places one `.ep-alert.ep-alert-warning` inside the controls card. It has a warning-triangle icon and:
  - Title: "Only 127 daily closes in 6M: too few for three models".
  - Body: "Log-linear trend channel and Record high / drawdown need 250, Technical indicators needs 200. Their targets are shown but may be unstable. Choose 1Y or longer for a reliable result."
  - Action: link button "Use 1Y".
  - Colours: `--status-warning-subtle` / `-border` / `-text`.

  Each affected row in the comparison table also carries a badge (see VA-41).
- App: VS:51-56, 83-94 joins the backend's per-model warning texts ("{model}: the period holds {have} closes; {need} are needed for a stable result.", `backend/src/app/valuation/domain/model_result.py:50-53`) and shows them as an amber `<ul>` (`text-amber-900`, `border-amber-300 bg-amber-50`). The list sits between the summary and the controls. It has no title, no icon and no "Use 1Y" action.
- Fix: Build one alert from `models[].warnings` (have/need), with the summary title, the per-model needs and a "Use {suggested_period}" action, inside the controls card. Use the status-warning tokens.
- Visual: not visible (design too-few-data has no app counterpart).

### VA-16: The fallback notice copy and style are wrong
- Category: wrong copy / wrong style/token. Severity: high
- Design: Main l.82-84 [fallback] places an `.ep-alert.ep-alert-info` between the controls card and the summary grid, with an info icon and:
  - Title: "Default model gives no value for this window; showing the consensus instead."
  - Body: "Your default model, Technical indicators, gives no targets for windows over 3 months. Targets and score below come from the consensus of the other models."
  - Action: link "Valuation settings" to the valuation settings.
- App: VS:54 shows `target_source.notices[].text` in the same amber list as the warnings. The text comes from the backend, "Technical indicators gives no targets; the targets come from the consensus." (`backend/src/app/valuation/domain/target_source.py:48`). The style is amber/warning rather than info. There is no title and no settings link.
- Fix: Show a dedicated info alert when there is a `targets_from_consensus` / `score_from_consensus` notice, with the design copy (model name from `notices[].model`, reason from that model's `no_value_reason`) and a link to `/settings#valuation-settings` (anchor exists: `features/settings/ValuationSection.tsx:360`).
- Visual: not visible (design fallback has no app counterpart).

### VA-17: The stale-data alert has the wrong copy and structure
- Category: wrong copy / wrong style/token. Severity: medium
- Design: Main l.53-55 [stale] has `.ep-alert.ep-alert-warning role="status"` with an icon, title "Market data unavailable", and body "Showing prices from 20 nov. Targets, score and accuracy use the close of 20 nov 2026 and update when the provider is back."
- App: SP:110-117 renders `<p role="alert" class="... border-amber-400 bg-amber-50 ... text-amber-900">` reading "Market data unavailable — showing prices from {date}". It has no title/body split, no sentence about targets, score and accuracy, `role="alert"` instead of status, an em dash, and Tailwind amber instead of the status-warning tokens.
- Fix: Use the warning alert with the design title and body. The date comes from `last_price_date` in ProjectionResponse.
- Visual: not visible (no stale image on either side).

### VA-18: The header data-age chip copy and icon differ
- Category: wrong copy / wrong style/token. Severity: medium (shared with D04)
- Design:
  - Fresh, Main l.50: `.ep-age` with a clock icon, "Prices as of 21 nov, 18:35" (no year, no age suffix).
  - Stale, Main l.49: `.ep-age.ep-age-stale` with a warning-triangle icon, "Stale: prices from 20 nov".
  - Style: 24px high, 12px/500, muted background and border (stale uses the status-warning tokens).
- App: `components/DataAgeBadge.tsx:39-52` shows "Prices as of 21 nov 2026, 18:35 · 2 h old" (year plus age suffix, no icon). When stale it shows "Stale" + "Prices as of … · … old" with `border-amber-400 bg-amber-50 text-amber-900`.
- Fix: Match the copy (no year, no age suffix; stale form "Stale: prices from {d mmm}"), add the icons, and use the `.ep-age` tokens.
- Visual: confirmed for the fresh form (Main vs desktop-symbol-fake-growth-fund.png: "Prices as of 28 nov 2026, 17:06 · just now", year and age suffix, no clock icon, plain border). Stale form not visible.

### VA-19: An extra "Last close … old" chip in the valuation section
- Category: extra element. Severity: medium
- Design: Main has no data-age element inside the valuation area. The only data-age chip is in the header (l.49-50).
- App: VS:82 `<DataAge seconds={p.data_age_seconds} stale={stale} />` renders "Last close 2 h old" or "Stale Last close …" (`DataAge.tsx:5-18`).
- Fix: Remove `DataAge` from the valuation section.
- Visual: confirmed (desktop-symbol-fake-growth-fund.png: "Last close 23 h old" chip under the controls).

---

## D. Summary: Valuation score card

### VA-20: The card title row is missing "Valuation score · {period}"
- Category: missing element. Severity: medium
- Design: Main l.91 row: `<span class="ep-kpi-label">Valuation score · {{period}}</span>` on the left, solid label badge on the right.
- App: VSum:64-75 has no "Valuation score" caption and no period. The badge and score sit in one `text-2xl` paragraph.
- Fix: Add the kpi label "Valuation score · {period preset}" with the badge right-aligned.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png).

### VA-21: The score is not shown as the big KPI value
- Category: wrong structure. Severity: medium
- Design: Main l.92 `<div class="ep-kpi-value num">{{scoreS}}</div>` (28px/36px, 600) on its own line under the title row, for example "+47".
- App: VSum:70-74 puts the score inline after the badge at `text-base font-normal`.
- Fix: Render the score as `.ep-kpi-value` on its own line.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: "+63" small and inline after the badge).

### VA-22: The label badge in the score card is outline-only; the design uses a solid fill
- Category: wrong style/token. Severity: high
- Design: Main l.91 `span.ep-val.ep-val-solid.ep-val-over`. Overpriced solid = background `--valuation-overpriced` #1d7a45, text `--valuation-overpriced-foreground` #ffffff, white leading diamond. bundle.css defines `ep-val-solid` only for `.ep-val-over`, so on price and underpriced fall back to the subtle `ep-val-on` / `ep-val-under` style. See VA-46 for the base badge.
- App: VSum:66 `<ValuationLabelBadge ... className="text-xl" />`: outline border plus coloured text, 20px.
- Fix: Overpriced uses the solid style. On price and underpriced use the subtle `ep-val` style. 13px, not text-xl.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: large outline "Overpriced" badge, green text on white).

### VA-23: The gauge track is a gradient; the design has three bordered zones with the active zone filled
- Category: wrong style/token. Severity: high
- Design: Main l.93 `.ep-gauge-track` is 12px high, a grid of `67fr 66fr 67fr` with a 2px gap and three spans:
  - Underpriced: `--valuation-underpriced-subtle` fill, 1px `--valuation-underpriced` border.
  - On price: the same pattern with the on-price tokens.
  - Overpriced: the same pattern with the overpriced tokens.

  The zone holding the score gets class `on`, which fills it with the solid token. The marker `.ep-gauge-marker` is 4px wide, 24px tall, top −6px, `--foreground`, with a 2px `--card` ring. The track spans the card width.
- App: VSum:26 is a single `rounded-full` bar with `bg-gradient-to-r from-label-underpriced/30 via-label-on-price/30 to-label-overpriced/30`, fixed `w-64` (256px). Threshold ticks are 1px lines (VSum:28-35). The marker is `h-5 w-1.5` (20×6px) with no ring.
- Fix: Build the three-zone track at full card width, fill the active zone, and use the 4×24 marker with the card ring. Keep the zone split from the API thresholds.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: a 256px rounded gradient bar from beige to green, tick lines at the thresholds, no filled zone).

### VA-24: The gauge scale labels and end captions are wrong
- Category: wrong copy. Severity: medium
- Design: Main l.94 `.ep-gauge-scale` places five 11px tabular labels: "−100" (left 0), "−33", "0", "+33", "+100" (right). Main l.95 adds a caption row: "Very cheap" on the left, "Very expensive" on the right.
- App: VSum:43-49 shows three spans: "−100 cheap", "−33 · +33" (centred), "+100 expensive". There is no "0", and the words are "cheap"/"expensive", not "Very cheap"/"Very expensive".
- Fix: Use the five positioned labels (thresholds from the API) and a separate caption row "Very cheap" / "Very expensive".
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: "−100 cheap  −33 · +33  +100 expensive").

### VA-25: The score explanation footer is missing
- Category: missing element. Severity: medium
- Design: Main l.97 `p.ep-help` at the bottom of the card with a top border: "Score of the target source ({consName}). Above +33 is overpriced: the price is high compared with its own history, a good moment to sell."
- App: no such text.
- Fix: Add the footer. Take the name from the target source and +33 from `thresholds.upper`.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png).

### VA-26: The gauge aria-valuetext format differs
- Category: wrong copy. Severity: low
- Design: Main l.90 / script l.492: `aria-valuetext` "+47, overpriced" (comma, lower case).
- App: VSum:25 gives "+47 Overpriced".
- Fix: Use the "{score}, {label lower case}" format.
- Visual: not visible (attribute only).

---

## E. Summary: Suggested limit sell price card

### VA-27: The info button next to "Suggested limit sell price" is missing
- Category: missing element. Severity: low
- Design: Main l.114-115: the kpi label "Suggested limit sell price" is followed by a 24px ghost icon button (info circle) with aria-label "What is the suggested limit sell price?". The tooltip text is not in the design.
- App: VSum:79 is a plain `<p>` label with no button.
- Fix: Add the info button. The tooltip copy has to be decided (not in the design).
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png).

### VA-28: The price and "by {date}" are not on one baseline row
- Category: wrong structure. Severity: low
- Design: Main l.116 is one row with baseline alignment: `.ep-kpi-value` (28px) price, then "by **22 feb 2027**" at 14px with the date bold 600.
- App: VSum:82-83 has the price at `text-3xl` (30px) on one line and "by {date}" as a separate `text-sm` paragraph without bold.
- Fix: Put both in one baseline row and make the date bold.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: "by 27 dec 2026" on its own line, not bold).

### VA-29: The "above the last close" sentence is missing
- Category: missing element / needs backend. Severity: medium
- Design: Main l.117: "The high target. **+6,60%** above the last close of € 98,31 (21 nov 2026)." The percentage is signed, 2 dp, `(high / last − 1) × 100`.
- App: none.
- API: the last close is available (`history[-1].close`, `last_price_date`), but there is no field for high-versus-last-close. Computing a percentage in the frontend would be logic, which conflicts with "frontend holds no business logic". **Needs backend**: valuation module, add a field to `TargetSourceResponse`, for example `high_vs_last_close` (ratio).
- Fix: Add the sentence using an API-supplied ratio.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png).

### VA-30: Fair and Low are one text line; the design has two stat blocks
- Category: wrong structure / wrong copy. Severity: medium
- Design: Main l.119-122: a right column with a left border and two `.sv-stat` blocks. Each has a caption ("Fair" / "Low"), an 18px/600 value and a help line ("expected price" / "bad case").
- App: VSum:84-86: one muted line, "Fair € x · Low € y".
- Fix: Render the two stat blocks with captions and help words.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: one muted line "Fair € … · Low € …").

### VA-31: The target source footer row (name, sub-text, settings link) is missing or reduced
- Category: missing element / wrong copy. Severity: medium
- Design: Main l.124-127 is a bordered-top row, 13px: "Target source: **{consName}** · {consSub}" on the left and a link "Valuation settings" (`#settings-valuation`) on the right. Example consSub values:
  - "equal weights, Monte Carlo not in the score"
  - "Technical indicators gives no targets for this window, the others are re-weighted"
  - "your default model, Technical indicators, gives no value for this window"
  - "three models have too few data points in 6M"
- App: VSum:91 shows `<p class="text-xs text-muted-foreground">{sourceName(p)}</p>`. There is no "Target source:" prefix, no sub-text and no link.
- Fix: Add the full footer row with the prefix, a bold name, the sub-text and a link to `/settings#valuation-settings`.
- **Needs backend** for consSub: the API has `consensus.models_used` and settings `weights`, but nothing explains weighting, exclusion or why models are left out. Writing that text in the frontend would encode rules. Valuation module: add, for example, `target_source.summary` text (or structured weights plus excluded-model reasons) to `ProjectionResponse`.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: a lone 12px "Consensus of 4 models" line). See also VA-72V for the model count.

### VA-32: The fallback target source name format
- Category: wrong copy. Severity: low
- Design: Main script l.334 [fallback] `consName: 'Consensus of 3 models (fallback)'`.
- App: `labels.ts:58` gives `${consensus} (fallback from ${model.model_name})`, for example "Consensus of 3 models (fallback from Technical indicators)".
- Fix: Use "Consensus of N models (fallback)". The default model is already named in the sub-text and the notice.
- Visual: not visible (no app fallback image).

### VA-33: No-targets state for the limit card (not in the design)
- Category: n/a. Severity: n/a
- App: VSum:89 shows "No targets for this window". No design frame covers a target source with no targets. Listed under "could not verify".
- Visual: not visible.

---

## F. Chart card: "Price and targets"

### VA-34: The Chart / Table switch is a single toggle button
- Category: wrong structure. Severity: medium
- Design: Main l.144-147: `div.ep-seg` with two buttons, each with an icon: a line-chart icon with "Chart", and a table-grid icon with "Show as table" (`aria-pressed`). The switch sits in the card header, top right.
- App: VS:120-127: one `Button variant="secondary" aria-pressed={asTable}` reading "Show as table", placed at the end of the legend row.
- Fix: Use a two-option segmented control with icons in the card header.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: one grey "Show as table" button at the right end of the legend row, no icons).

### VA-35: The legend toggles are checkboxes, not legend buttons, and the Price item and target chip are missing
- Category: wrong structure / missing element. Severity: high
- Design: Main l.150-156 `.ep-chart-legend`, in this order:
  1. A static "Price" item with a 14×2px `--chart-price` line swatch.
  2. One `button aria-pressed` per model: 28px high, 1px border, radius 6px, card background. The swatch is 14×10 with a 1.5px border in the model colour and a fill of `color-mix(model 20%)`. When off: muted background and text, swatch opacity .25.
  3. A target source chip: 1px `--target-source` border, 600 weight, swatch with 2px `--model-consensus` border and `rgba(31,61,99,.2)` fill, the name ("Consensus of 4 models"), and a dark "target" tag (11px, `--foreground` background, `--background` text).
- App: VS:105-119 renders native `<input type="checkbox">` labels with a 10px square swatch. There is no Price item and no target source chip.
- Fix: Rebuild as legend buttons per Main, with the Price item first and the target source chip last.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: browser checkboxes with dots, no Price item, no target chip).

### VA-36: Models with no targets are not shown as disabled in the legend
- Category: missing state. Severity: medium
- Design: Main l.153 + script l.504-510 [long, fallback, nohistory]: a model with no targets has `disabled`, `aria-pressed="false"`, `cursor: not-allowed`, a transparent swatch, and the suffix "· no targets" (12px muted).
- App: VS:105-119 shows an enabled checkbox for every model, including ones with `targets === null`. Toggling it does nothing because there is no band.
- Fix: Disable the toggle and add "· no targets" when `m.targets === null`.
- Visual: confirmed (design long-window vs state-valuation-long-window.png: Technical indicators has no targets yet its checkbox is checked and enabled, with no "· no targets").

### VA-37: Model colours differ from the design tokens
- Category: wrong style/token. Severity: high
- Design: tokens.css:
  - `--model-trend-channel` #1f6fb2
  - `--model-monte-carlo` #d08a00
  - `--model-record-high` #b5395f
  - `--model-technical` #2e9e6a
  - `--model-consensus` #1f3d63 (target source)
  - `--chart-price` #17212b
- App:
  - `labels.ts:41-46` uses trend #2563eb, monte_carlo #d97706, record_high #059669 (green), technical #9333ea (purple).
  - The price line is #64748b (PC:83-84) and the target band #0f172a (PC:97).
  - `index.css:47-51` defines yet another unused set (`--series-*` oklch values).
- Fix: Add the `--model-*`, `--chart-*` tokens to index.css with the design values and use them in `MODEL_COLOURS` and PC.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: record high green, technical purple, price line slate grey; design record high is raspberry, technical green, price near-black).

### VA-38: Band drawing differs (opacity, edges, fair dash patterns, shape)
- Category: wrong style/token. Severity: medium
- Design: Main l.165-171, script l.442-449.
  - Model bands: fill opacity 0.08, low/high edges 1px at stroke-opacity 0.6, fair line 2px with a distinct dash per model: trend `6 4`, MC `2 3`, record `10 3 2 3`, technical `4 2`.
  - Target source band: fill 0.2, edges 2px at opacity 1, fair 2.5px dash `8 4`.
  - Band edges fan out from today's close along a square-root curve (`last + (val − last)·√s`, script l.436-439).
- App: PC:24-62.
  - Fill opacity 0.12 (model) / 0.28 (target).
  - Low and high lines are full opacity, 1px or 2.5px.
  - The fair line uses `type: "dashed"` for every series at the same width as the edges.
  - The bands are straight lines from start to end.
- Fix: Apply the design opacities, widths and per-model dash arrays. Draw the edges as √-time curves between `start_price` and the end value; this is presentation only, since the API gives the endpoints.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png/state-valuation-long-window.png: straight-line fans instead of √-time curves, one dash style for every fair line, the target band is a dark grey fill).

### VA-39: The projection area shading, "Today" marker, end-of-window label, last-close label and end labels are missing or differ
- Category: missing element / wrong style/token. Severity: medium
- Design: Main l.159-192.
  - The projection region (today to window end) is shaded with `--muted` at opacity .7 (l.161).
  - The today line is dashed `4 3` in `--chart-today` #57636f, with a "Today" label at the top, 12px/500 (l.174, 187).
  - The window end date sits top-right (l.188).
  - The last close sits beside the end of the price line on a card background, 12px/600 (l.189), with an end-point dot r=4 in `--chart-price` and a 2px card stroke (l.176).
  - Right of the plot there are three target-source labels, "High € 104,80" (600), "Fair € …", "Low € …" (l.190; right margin 112px for them).
  - Grid `--chart-grid` #e7ebef, axis `--chart-axis` #8b96a3.
- App: PC:86-92.
  - The markLine is `type: "dotted"` in #64748b, with ECharts' default "Today" label at the line end.
  - There is no projection shading, end date label, last-close label, end dot or High/Fair/Low labels.
  - The grid uses `right: 24`.
  - Grid and axis colours are ECharts defaults.
- Fix: Add the shaded projection area, the dashed today line with its top label, the window-end label, the last-close label and dot, and the right-side High/Fair/Low labels. Use the chart tokens for grid and axis.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: no shaded projection area, dotted today line with a centred "Today" at the top, no end date, no last-close label or dot, no High/Fair/Low labels at the right).

### VA-40: The zoom minimap slider and initial zoom are missing
- Category: missing element. Severity: medium
- Design: Main l.177-183, 191-192, help l.194.
  - A 36px minimap under the plot (y 440) covers the whole analysis period plus the window. It shows a price area and line, the today tick, a selected range in `--chart-zoom-fill`, and two 8×24 handles.
  - Below it, labels for the period start and the window end date.
  - The initial view is zoomed to `t0 = −min(period, max(3·window, 3 months))` (script l.403).
  - Help text: "Drag the slider or scroll in the chart to zoom; the slider spans the {period} analysis period."
- App: PC:12 registers no DataZoom component. There is no slider, and the whole period shows. The chart is `h-96` (384px) against the design's 504px total (372px plot + axis + slider).
- Fix: Add an ECharts dataZoom slider and inside-zoom with the design styling and the initial window, and the start/end labels.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png/state-valuation-long-window.png: no slider; with Max (state-valuation-long-window.png) the whole 2012–2031 range shows at once).

### VA-41: Axis label formats
- Category: wrong style/token. Severity: medium
- Design: script l.421, 434: y ticks "€ 90" (euro sign, nl format, 0 dp unless the step is fractional), 11px muted tabular, right-aligned in a 48px gutter. x ticks are lower-case months, "nov 2026" (year on January, on the first tick, or whenever the step exceeds 1 month), stepping 1, 3 or 6 months.
- App: PC:117-118: ECharts defaults for `type: "time"` and `type: "value"`. There is no euro formatter or month-name formatter.
- Fix: Add axis label formatters and styling per the design.
- Visual: corrected — the images show the exact differences: y ticks have no euro sign ("60", "57"), x ticks are capitalised months with a bold year ("2026", "Mar", "May") or only years for long ranges ("2015", "2018" in long-window); the design uses lower-case "feb 2026"/"mar" or "jan 2024". Severity raised to medium (visible on every frame).

### VA-42: The chart help line under the chart is missing
- Category: missing element / wrong copy. Severity: low
- Design: Main l.194: "Shaded band: low to high. Dashed line: fair. Bands start at today's close and end on {endDate}. Drag the slider or scroll in the chart to zoom; the slider spans the {period} analysis period."
- App: none.
- Fix: Add the help text.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png).

### VA-43: Chart tooltip (cannot compare)
- Category: n/a
- Design: Main defines no hover tooltip.
- App: PC:113-116 has an axis tooltip that formats prices.
- Not reported as a difference; listed under "could not verify".
- Visual: not visible.

### VA-44: The chart aria-label is generic
- Category: wrong copy. Severity: low
- Design: Main l.159 / script l.512: `aria-label` "Price over the {period} analysis period, with low, fair and high bands per model from today to {endDate}. Target source high {€}. Use Show as table for exact values."
- App: PC:129: "Price history with projected low, fair and high bands".
- Fix: Use the design's dynamic label.
- Visual: not visible (attribute only).

---

## G. Chart card: table view ("Show as table")

### VA-45: The bands table has the wrong columns, no caption, no target row style, and the price history table is missing
- Category: wrong structure / missing element. Severity: medium
- Design: Main l.197-211 uses a 12-column grid.
  - Left (span 7): caption "Targets on {endDate}" and an `.ep-table` with columns **Model | Low | Fair | High**. Rows are every model, including no-target models showing "—" (script l.391), then the target source row with class `ep-target`.
  - Right (span 5): caption "Price history ({period})", an `.ep-table` with Date | Close (8 rows), and a pager "1–8 of {closes}" with Previous/Next outline small buttons.
- App: BT:13-40 is a single bare table with columns **Band | From | To | Start price | Low | Fair | High**. It has no caption and no target row emphasis; the row is named "Target source" rather than the source name. It leaves out models without bands and models toggled off (VS:133). There is no price history table or pager.
- Fix: Match the two-table layout. Use Model/Low/Fair/High with all models and the target source name, and the paginated Date/Close table from `history`.
- Visual: not visible (no image of either side's table view).

---

## H. Model comparison card

### VA-46: The valuation label badge style is wrong (shared by the comparison table and the dashboard LabelsTile)
- Category: wrong style/token. Severity: high
- Design: bundle.css `.ep-val`: inline-flex, 24px high, padding 0 8px, radius 4px, 13px/500, an 8px leading glyph, and a **filled subtle background**:
  - Overpriced: background `--valuation-overpriced-subtle` #e3f3e9, text `--valuation-overpriced-text` #135e33, glyph a #1d7a45 diamond (rotated square).
  - On price: background #edf0f3, text #3f4954, glyph a filled #6b7682 circle.
  - Underpriced: background #e6eef7, text #2c4f75, glyph a hollow circle with a 2px #3b6694 border.
  - `.score` inside the badge: weight 400, opacity .9.
- App: VLB:6-10, 24 uses `border px-2 py-0.5 text-sm font-medium`, outline only (border and text in the label colour), with no background and no glyph. The colours (`index.css:42-44`) are overpriced oklch(0.55 0.13 160), on price oklch(0.6 0.02 255), and **underpriced oklch(0.65 0.13 70), an amber/orange**, where the design uses blue #3b6694. The same component is used in `LabelsTile.tsx:34`, so the dashboard tile has the same problem.
- Fix: Add the `--valuation-*` tokens (base, subtle, text, foreground) and restyle VLB as `.ep-val` with glyphs, plus an optional solid variant.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png/state-valuation-long-window.png: outline badges without fill or glyph; the underpriced amber shows in the left end of the gauge gradient, where the design's underpriced zone is blue). Score in the table is a number, so the table badge itself is only seen in the summary.

### VA-47: The table wrapper and header styling
- Category: wrong style/token. Severity: medium
- Design: `.ep-table-wrap` (1px border, radius 8px, card background), `.ep-table` (13px). `th` is 12px/500 muted on a `--muted` background, 36px high. `td` rows have `sv-table` padding of 9px top and bottom, aligned top. Row hover uses `--accent`.
- App: CT:57-59 is a bare `table w-full text-sm` with `border-b` rows. There is no wrapper border, header background or hover.
- Fix: Apply the design table styling.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: no wrapper border, bold dark header on the page background, only bottom rules).

### VA-48: The "Range vs last close" column is missing
- Category: missing element. Severity: medium
- Design: Main l.242 header "Range vs last close" (width 168px). Main l.263-272 cells are 150×20 mini bars: a 2px `--chart-grid` baseline; a 12px bar from low to high in the model colour at opacity .3 (target .45); a 2px × 18px fair tick; and a dashed `--foreground` line at the last close. The shared scale covers all rows plus the last close (script l.372-375). No-target rows show only the baseline and the price line.
- App: CT:59-77 has no such column.
- API: low/fair/high per model and the last close (`history[-1].close`) are available; the positions are presentation only.
- Fix: Add the column after High.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png).

### VA-49: The Score column shows only a number; the design shows a label badge with the score
- Category: wrong structure / needs backend. Severity: medium
- Design: Main l.274: `<span class="ep-val ep-val-{over|on|under}">{label} <span class="score">{score}</span></span>` for each model and for the target source row, for example "Overpriced +54". The column is left-aligned (no `r` class, l.243).
- App: CT:104, 121-123 shows `formatScore(m.score)`, right-aligned, with no label.
- API: `ModelProjectionResponse` has `score` but **no `label`** (`openapi.json` ModelProjectionResponse properties: accuracy, model, model_name, no_value_reason, score, targets, touch_probability, warnings). Deriving the label from thresholds in the frontend would be business logic. `TargetSourceResponse.label` exists for the last row. **Needs backend**: valuation module, add `label: ValuationLabel | null` to `ModelProjectionResponse`.
- Fix: Render a `ValuationLabelBadge` with the score for each row, left-aligned.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: plain "+100", "+53", right-aligned).

### VA-50: The Monte Carlo "adds targets only" note is in the wrong cell; the score "—" is not stacked with it
- Category: wrong structure. Severity: low
- Design: Main l.275: in the **Score** cell, "—" (muted, aria-label "No score") with "adds targets only" (13px muted) under it.
- App: CT:89-91 puts "adds targets only" under the model name. The score cell shows only "—" (CT:104).
- Fix: Move the note into the Score cell under the dash.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: "adds targets only" under "Monte Carlo (GBM)", score cell shows a lone dash).

### VA-51: Model cell structure: no colour swatch and no "target" tag
- Category: missing element. Severity: medium
- Design: Main l.251-258: `td.wrap` (min-width 250px) holds a 10×10 radius-2 colour swatch in the model colour, the name, an optional note line (13px muted), and an optional warning badge. The target source row adds a dark "target" tag (11px/600, `--foreground` background, `--background` text) after the name and uses `--model-consensus` for the swatch.
- App: CT:82-92 shows the name and small notes. There is no swatch and no "target" tag (CT:109).
- Fix: Add the swatch and the "target" tag.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png).

### VA-52: Monte Carlo touch-chance copy and format
- Category: wrong copy. Severity: low
- Design: script l.379: "Chance to touch the high within {winText}: {n}%", for example "Chance to touch the high within 3 months: 19%" (integer).
- App: CT:86 "Chance to touch high: {formatFraction(...)}". The window is missing, the wording differs, and `formatFraction` can show decimals ("19,23%").
- Fix: Use the design wording with the window text and a whole-percent format.
- Visual: confirmed (desktop-symbol-fake-growth-fund.png: "Chance to touch high: 16,05%"; state-valuation-long-window.png: "19,23%").

### VA-53: No-target rows: the targets cells are merged with "No value — reason"; the design has three "—" cells and a note under the name
- Category: wrong structure / wrong copy. Severity: medium
- Design: script l.380, 391; Main l.260-262. Low, Fair and High each show "—" in muted text (`tCls: 'ep-muted'`). The reason appears as a note under the model name: "No targets for windows over 3 months", with " · your default model" added when it is the default (`isDefault`, [fallback]).
- App: CT:99-103 renders `<td colSpan={3}>No value — {no_value_reason}</td>`. There is no "your default model" suffix.
- Fix: Render three muted "—" cells and move `no_value_reason` (plus "· your default model" when `model === target_source.default_model`) under the name.
- Spec conflict: D08 l.28: "'No value' with the reason where a model gives none". The app's "No value" wording follows the spec; the design shows "—" with the reason as a note.
- Visual: confirmed (design long-window vs state-valuation-long-window.png: "No value — No targets for windows over 3 months" spans Low to High, right-aligned).

### VA-54: Accuracy cells for "not applicable" are merged, land under Samples, and the copy differs
- Category: wrong structure / wrong copy. Severity: medium-high
- Design: script l.383 [long, fallback, nohistory] for technical with no targets: Hit rate "n/a", Median error "n/a", Samples "—", each muted in its own cell.
- App: CT:29-34 shows one `colSpan={3}` cell "n/a", optionally with the reason under it.
- Fix: Render three separate muted cells: n/a | n/a | —.
- Visual: corrected — in long-window the merged, right-aligned "n/a" cell lands under the **Samples** header, so Hit rate and Median error look blank and the n/a reads as a sample count (design long-window shows n/a | n/a | — under their own headers). Severity raised to medium-high; the same right-aligned colSpan would put "Not enough history (13)" under Samples too (CT:22-34).

### VA-55: "Not enough history" format
- Category: wrong copy / needs backend. Severity: medium
- Design: script l.384 [nohistory] for Monte Carlo: Hit rate "Not enough history", Median error "—", Samples "13 of 20", each muted in its own cell.
- App: CT:22-27 shows one `colSpan={3}` cell "Not enough history (13)".
- API: `AccuracyResponse.samples` exists, but the **required minimum ("of 20") does not**. **Needs backend**: valuation module, add for example `min_samples` (or `samples_needed`) to `AccuracyResponse`.
- Fix: Three cells: "Not enough history" | "—" | "{samples} of {min_samples}".
- Visual: not visible (design not-enough-history has no app counterpart).

### VA-56: The hit rate format has an extra decimal
- Category: wrong copy. Severity: low
- Design: script l.385: `hit = x.hit + '%'`, a whole percent such as "41%". Median error is a signed 1-dp percent, "−1,8%" (matches the app).
- App: CT:38 `formatRatio(a.hit_rate)` with one decimal ("41,0%"; `lib/format.ts:145-164`).
- Fix: Show the hit rate as a whole percent.
- Visual: confirmed (desktop-symbol-fake-growth-fund.png: "30,2%", "7,1%").

### VA-57: Samples have no thousands separator
- Category: wrong copy. Severity: low
- Design: script l.385: `samp = nl(x.samp, 0)` gives "1.008" (nl-NL grouping).
- App: CT:48 `{a.samples}` gives the raw "1008".
- Fix: Format with nl-NL grouping.
- Visual: confirmed (state-valuation-long-window.png: "2583", "2584"; design "1.008").

### VA-58: The accuracy columns have no group separator
- Category: wrong style/token. Severity: low
- Design: Main l.244, 277: the Hit rate `th` and `td` have `border-left: 1px solid var(--border)`, which separates the accuracy group.
- App: none.
- Fix: Add the left border on the Hit rate column.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png).

### VA-59: The target source row emphasis differs
- Category: wrong style/token. Severity: medium
- Design: bundle.css `.ep-table tr.ep-target td`: background `--target-source-subtle` #e9eef5, font-weight 600, `border-top: 2px solid var(--target-source)` (#17212b). The row also has the swatch, the "target" tag and the consSub note (script l.381).
- App: CT:108 `className="bg-muted font-semibold"`: no 2px top rule, the muted rather than target-subtle background, and no note.
- Fix: Use the `ep-target` styling and add the note.
- Visual: corrected — confirmed (muted grey row, no 2px top rule, no note), and the images add one more difference: the target-source name is indented 8px (`pl-2`, CT:109) so it does not line up with the model names above it; in the design all names line up after their swatches.

### VA-60: The hit-rate info tooltip trigger, style and copy differ
- Category: wrong style/token / wrong copy. Severity: medium
- Design:
  - Trigger, Main l.244: a 22px ghost icon button with a 14px SVG info circle, aria-label "What are hit rate and median error?", `aria-describedby="acc-tip"`.
  - Tooltip, Main l.231: `.ep-tip-body`, a **dark** tooltip (`--foreground` background, `--background` text, 12px, radius 6px, `--shadow-md`, max-width 340px) anchored at the card's top right. Text: "**Hit rate:** share of past dates where the high was reached within the same window length.<br>**Median error:** typical distance between the fair target and the actual price at window end." (bold terms, line break).
- App:
  - Trigger: CT:67-73 `InfoTip` with the text glyph "ⓘ", label "About hit rate and median error".
  - Tooltip: `InfoTip.tsx:57-63`, a light popover (`bg-background border text-foreground`, w-72).
  - Text: CT:8-11 adds "(below zero: the fair target was too high)", with no bold and no line break.
- Fix: Use the SVG icon button, the dark `.ep-tip-body` style, the design copy and aria-label.
- Spec conflict: none. The D08 l.52 tooltip text equals the design's.
- Visual: confirmed for the trigger (Main vs desktop-symbol-fake-growth-fund.png: a small text glyph after "Hit rate"). The tooltip body is only visible in Main (dark, anchored top right); the app's popover is not in any image.

### VA-61: An extra "Median absolute error" tooltip on each median-error value
- Category: extra element. Severity: low
- Design: Main l.278 median error cells are plain text.
- App: CT:40-46 wraps each value in an `InfoTip` showing "Median absolute error: x%".
- Fix: Remove the per-cell tooltip.
- Visual: not visible.

### VA-62: The three explanatory paragraphs under the table are missing
- Category: missing element / wrong copy. Severity: medium
- Design: Main l.284-288: a 3-column grid of `.ep-help` paragraphs.
  - "**Hit rate**: how often, on past dates in the {period} period, the price reached the model's high within {winText}. Higher means a limit order at the high would have filled more often."
  - "**Median error**: typical gap between the fair target and the actual close at window end. Negative means the price usually ended below the fair target, so the model was too high."
  - "**Samples**: past dates tested, each using only prices known on that date. Range: low to high band, fair as a tick, last close as a dashed line."
- App: none. The only explanation is the tooltip.
- Fix: Add the three paragraphs.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png).

### VA-63: The too-few-data badge per model row is missing
- Category: missing element. Severity: medium
- Design: Main l.257 [fewdata]: in the model cell, `.ep-badge.ep-badge-warning` (22px, warning-subtle background and border, triangle icon) reading "Too few data: 127 of 250 closes needed" (script l.336, 389).
- App: CT has no per-row warning. The warnings appear only in the top amber list (VS:83-94).
- API: `models[].warnings[]` has `kind`, `have` and `need`, so this is supported.
- Fix: Render the badge from the warning's have/need.
- Visual: not visible (design too-few-data has no app counterpart).

### VA-64: The table caption is missing
- Category: missing element. Severity: low
- Design: Main l.236: a visually hidden `<caption>` "Target prices, score and accuracy per model, with the target source in the last row". The card is labelled by its h2 (`aria-labelledby="cmp-t"`).
- App: CT:57 uses `aria-label="Model comparison"` and no caption.
- Fix: Add the caption and the heading labelling.
- Visual: not visible.

### VA-65: The Score column alignment
- Category: wrong style/token. Severity: low
- Design: Main l.243: `<th scope="col">Score</th>`, left-aligned.
- App: CT:64 `text-right`.
- Fix: Left-align it (it holds a badge, VA-49).
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png).

---

## I. Recalculating state [recalculating]

### VA-66: The skeletons are generic blocks, not content-shaped, and the advice notice in the limit card is lost
- Category: wrong structure. Severity: medium
- Design:
  - Score card, Main l.99-107: skeleton rows (140×14 + 90×24, 72×32, track 12px, scale 10px, footer 30px).
  - Limit card, Main l.130-137: 180×14, 260×32, 320×14, two 80×52 stat blocks behind a left border, a 70% line. The `.ep-advice` notice stays.
  - Chart card, Main l.213-223: y-label skeletons, a 928×372 plot skeleton, a 928×36 slider skeleton. The card header, help and legend stay.
  - Comparison card, Main l.291-297: real table headers with skeleton cells (5 rows; sized per column).
  - Skeleton colour `--skeleton` #e6eaef, no animation.
- App: VS:96-99 has a single `Skeleton h-32` in place of the summary. VS:130 has `Skeleton h-96` for the chart. VS:148-149 has `Skeleton h-48` for the table, with no headers.
- Fix: Build per-card skeletons as in Main, keep the comparison table headers, and keep the advice notice.
- Spec conflict: none. D08 l.41 "skeletons on the affected parts only" agrees.
- Visual: not visible for recalculating. state-loading-symbol.png is the first load (header and page skeletons, one big block), which has no design frame.

### VA-67: The comparison headers in the loading table include "Range vs last close"
- Covered by VA-48/VA-66. The skeleton table header row is Model, Low, Fair, High, Range vs last close, Score, Hit rate, Median error, Samples (Main l.293).
- Visual: not visible.

---

## J. Global tokens relevant to this slice

### VA-68: Font family
- Category: wrong style/token. Severity: medium (likely shared with the global audit)
- Design: tokens.css `--font-sans: "IBM Plex Sans", …` and `--font-mono: "IBM Plex Mono", …` (Main l.13 loads both from Google Fonts). The ISIN uses `.ep-mono`.
- App: `index.css:54-56` sets `--font-ui: "Inter", …`, with no mono token.
- Fix: Switch to IBM Plex Sans/Mono.
- Visual: confirmed (Main vs desktop-symbol-fake-growth-fund.png: the app renders Inter; the design renders IBM Plex Sans, with a mono ISIN).

### VA-69: Status, target-source, chart and valuation tokens are absent from index.css; the components use Tailwind amber
- Category: wrong style/token. Severity: medium
- Design: tokens.css defines `--status-warning*` (#b86e00 / #fcf2df / #8a5100 / #ecc98a), `--status-info*`, `--target-source`, `--target-source-subtle`, `--chart-*`, `--valuation-*` (base, foreground, subtle, text), `--skeleton`.
- App: `index.css:11-57` has none of these. Only `--warning`, `--info` and `--label-*` exist, with different values. VS:84-90, SP:113, DataAge:12 and DataAgeBadge:45 use `amber-*` Tailwind palette classes.
- Fix: Add the design tokens and replace the amber classes with status-warning tokens.
- Visual: not visible as tokens; no amber element appears in the app images (the data is fresh).

---

## K. Dark theme and phone width
- The design defines **no dark theme** (tokens.css has only `:root`; bundle.css has one `@media`, which is `prefers-reduced-motion`) and **no phone-width frame**. D08 says "desktop-only". Nothing to compare.

---

## L. New findings from the visual check

### VA-70V: Prices show up to 4 decimals and ragged decimals; the design shows 2
- Category: wrong format. Severity: medium
- Images: Main vs `desktop-symbol-fake-growth-fund.png` / `desktop-symbol-fake-steady-fund.png` / `state-valuation-long-window.png`.
- Design: every price has exactly 2 decimals: header quote "€ 98,31", limit "€ 104,80", Fair/Low "€ 97,75", table cells "€ 84,70", chart labels "High € 104,80".
- App: header "€ 53,659", limit "€ 54,6425", "Fair € 52,2004 · Low € 49,2256", table "€ 50,0723", "€ 53,875", "€ 30,621", "€ 99,34". The digit count varies per cell, so the right-aligned price columns do not line up on the decimal comma.
- Code: `lib/format.ts:5-11` (`euro` formatter: `minimumFractionDigits: 2, maximumFractionDigits: 4`), used by `formatPrice` (`lib/format.ts:17`) in VSum:82,85 and CT:95-97,112-114, and by the header quote.
- Fix: Show prices with 2 decimals in this slice, as the design does. Conflict to note: ADR 0004 keeps prices at 4 dp "when stored or shown"; the owner decides whether display follows the design (2 dp) or the ADR.

### VA-71V: The period hint shows the raw enum "MAX"
- Category: wrong copy. Severity: low
- Images: design long-window/Main (hint uses the preset label, e.g. "3Y", and the button reads "Max") vs `state-valuation-long-window.png` ("Suggested for a 5-year window: MAX").
- Code: `features/valuation/ValuationControls.tsx:118` prints `{suggested}` (the `PeriodPreset` value) instead of its label from `PERIOD_PRESETS` (`labels.ts:31`, `{ value: "MAX", label: "Max" }`).
- Fix: Print the preset's label ("Max").

### VA-72V: The consensus name counts a model that gives no targets
- Category: wrong copy / needs decision (possibly backend). Severity: medium
- Images: design long-window ("Consensus of 3 models" when Technical indicators gives no targets, in the legend chip, limit footer, score footer and table row) vs `state-valuation-long-window.png` ("Consensus of 4 models" while Technical indicators shows "No value — No targets for windows over 3 months").
- Code: `features/valuation/labels.ts:57` builds the name from `p.consensus.models_used.length`; the backend puts a model in `models_used` when it has targets **or** a score (`backend/src/app/valuation/domain/consensus.py:66-70`), so a score-only model is counted. The design counts the models whose targets make up the consensus targets.
- Fix: Decide what N means in "Consensus of N models". If it is the models behind the targets (design), the API should expose that list (for example `consensus.target_models`), since filtering in the frontend would be logic. Valuation module.

### VA-73V: The two control groups do not line up at the top
- Category: wrong layout/alignment. Severity: low
- Images: Main (both labels "Sell within" and "Analysis period" on one line, inputs on one line, help lines on one line) vs `desktop-symbol-fake-growth-fund.png` ("Analysis period" sits about 24px above "Sell within"; the period buttons sit above the window input row; the period hint hangs at the bottom).
- Code: `features/valuation/ValuationControls.tsx:43` (`flex flex-wrap items-end gap-8`): bottom-aligning a group with a help line under it against one without pushes the labels apart.
- Fix: Top-align the groups (and add the window help line, VA-08), inside the controls card (VA-02).

### VA-74V: The projection is squeezed to the right edge with no room for the end labels
- Category: wrong layout. Severity: medium
- Images: Main / long-window (projection region about 230px wide, shaded, with "22 feb 2027" at its top right and a 112px right margin holding "High / Fair / Low" labels) vs `desktop-symbol-fake-growth-fund.png` (a 1-month window gets about 75px at the very right edge of the plot, the fan touches the plot border) and `state-valuation-long-window.png` (Max period: 15 years of history compressed into three quarters of the width, the fan into the last quarter).
- Code: `features/valuation/ProjectionChart.tsx:112` (grid `right: 24`) and PC:117 (`xAxis: { type: "time" }` with no initial zoom, so the x range is the whole history plus the window).
- Fix: Covered by VA-39 (right margin and labels) and VA-40 (initial zoom `t0 = −min(period, max(3·window, 3 months))`); listed separately because it is the most visible layout difference in the chart.

---

## Needs backend (summary)

| ID | Missing | Owning module |
| --- | --- | --- |
| VA-29 | High versus last close ratio for the limit-card sentence (`target_source.high_vs_last_close`) | valuation |
| VA-31 | Target-source explanation sub-text (weights, models left out and why), e.g. `target_source.summary` | valuation |
| VA-49 | Per-model `label` on `ModelProjectionResponse` (only `score` today) | valuation |
| VA-72V | The models behind the consensus targets (for "Consensus of N models"); `models_used` also counts score-only models | valuation (decision first) |
| VA-55 | Required sample count for "not enough history" ("13 of 20"), e.g. `AccuracyResponse.min_samples` | valuation |

Supported by the current API (no backend change): window end date (`window_end`), last close and date (`history`, `last_price_date`), too-few-data have/need (`models[].warnings`), fallback notices (`target_source.notices` with `model`), no-value reason, touch probability, suggested period, thresholds, history for the price-history table, the range bars.

## Spec conflicts (owner decides)
- VA-70V: ADR 0004 shows prices at 4 dp; the design shows every price at 2 dp.
- VA-53: D08 l.28 "'No value' with the reason where a model gives none". The design shows "—" in the target cells with the reason as a note under the model name.
- Model name "Monte Carlo GBM" (design META, Main script l.319) vs "Monte Carlo (GBM)" (D08 l.51 and backend `model_result.py:27`). Not filed as a finding, because the app follows the spec and the backend name. The owner may want to align the design.
- Default sell window (VA-09): D08 l.49 gives "e.g. 3 months", so it is not a hard requirement. The design frame (a) uses 3 months. Not a conflict, noted for context.

## Could not verify
- `project/Symbol-stale.dc.html` is listed in `canvas.json` (frame "(g) Stale data") but is **not among the artifact's published files**. The stale frame was audited from Main's `variant="stale"` branch, which the other frames use the same way. The missing wrapper might have set extra props.
- No error-state frame exists in the design (projection request failure). The app's `role="alert"` problem-detail text (VS:73-77) cannot be compared.
- No initial-load (first fetch, no data yet) frame. Only recalculating is designed. The app shows `Skeleton h-32` (VS:78).
- Custom period date entry UI (VA-14), the limit-price info tooltip copy (VA-27), the target source with no targets (VA-33) and the chart hover tooltip (VA-43): not specified in the design.
- Main l.91 hard-codes the score-card badge as "Overpriced" in every variant (a design artefact). The intended solid style for on price and underpriced is undefined in bundle.css (`ep-val-solid` exists only for `ep-val-over`).
- Rendered visuals: now checked against images (see Visual check). Exact pixel sizes of ECharts output were still not measured.
