# Audit 08: Portfolio performance and the Box 3 tax estimate

Design: claude.ai Design artifact `TjQNhHWQXAmmVEHoFXSCpS` (version read: 1795880891-ca92). Artboards read: `Main.dc.html` (modes chart / table / loading / empty, used by `Wallet-table`, `Wallet-loading`, `Wallet-empty`), `Box3.dc.html` (modes filled / missing / loading, used by `Box3-missing`, `Box3-loading`), `canvas.json` (incl. note "D07 decisions"), `tokens.css`, `ds/etfplanner/components/bundle.css`.

Code paths are relative to `frontend/src/`. API: `openapi.json` (root) and `frontend/src/api/generated/`.

Owning backend modules: `GET /api/v1/performance` is `portfolio` (`backend/src/app/portfolio/adapters/inbound/performance_http.py`); `GET /api/v1/box3/estimates/{year}` is `taxation` (`backend/src/app/taxation/adapters/inbound/http.py`).

Counts: 55 findings (PF 29, BX 26). High 27, medium 20, low 8. After the visual check: 61 findings (PF 31, BX 30); new: medium 2, low 4 (high 27, medium 22, low 12).

## Visual check

Image pairs compared (design `designshots/` vs app `shots/`, 1440px):
- `performance--Main.png` vs `desktop-wallet.png` (chart view)
- `performance--Wallet-table.png` vs `state-wallet-performance-table.png`
- `performance--Wallet-loading.png` vs `state-loading-wallet.png`
- `performance--Wallet-empty.png` vs `empty-wallet.png`
- `performance--Box3.png` vs `state-box3-with-rates.png`
- `performance--Box3-missing.png` vs `state-box3-missing-rates.png` and `desktop-box3.png` (both the no-rates state for 2026)
- `performance--Box3-loading.png` vs `state-loading-box3.png`
- `empty-box3.png` (no holdings) has no design counterpart; used for BX-15 and BX-30V. `phone-wallet.png` / `phone-box3.png` not compared (design is desktop only).

Result for the 55 existing findings: confirmed 42, not visible 8 (PF-14, PF-15, PF-16, PF-19, BX-05, BX-08, BX-15, BX-24), corrected 5 (PF-07, PF-08, PF-11, PF-21, BX-10), removed as wrong 0. New findings: 6 (PF-30V, PF-31V, BX-27V, BX-28V, BX-29V, BX-30V).

Design states with no app image (source-only): chart hover crosshair and tooltip card (PF-14, PF-15); Box 3 for a future year with the "No value for 1 jan 2027 yet" empty table (BX-15, the app picker does not offer 2027); the app's missing-prices variant on Box 3 (BX-08, no design either); fiscal-partner rows (BX-24, not in the fake data).

---

## Screen 1: Wallet, Performance section

### Widget 1.1: Section container and header

**PF-01** | wrong structure | high
- Design: `Main.dc.html` l.103: Performance is a white card, `<section class="ep-card" aria-labelledby="perf-t">` (card bg, 1px `--border`, `--radius-lg`, `--shadow-sm`); header padded `16px 20px 0`.
- App: `features/wallet/PerformanceSection.tsx:79` is a bare `<section className="mb-8">`, no card, no border, no padding; the chart sits directly on the page background.
- Fix: Wrap the whole section (header, figures, chart/table) in a Card with the design padding.
- Visual: confirmed (desktop-wallet.png: chart sits on the page background, no card edge, shadow or padding).

**PF-02** | missing element | medium
- Design: `Main.dc.html` l.107: subtitle under the h2: `Daily, 3 jan 2022 to 21 nov 2026. Net invested is buys minus sales.` (`ep-small ep-muted`, 13px).
- App: `PerformanceSection.tsx:80-83` has only the `Performance` h2.
- Fix: Add the subtitle "Daily, {first date} to {last date}. Net invested is buys minus sales." from `points[0].date` / `points[-1].date` (API supports it).
- Visual: confirmed (no subtitle under "Performance").

**PF-03** | missing element | high
- Design: `Main.dc.html` l.111-116: period segmented control `<div class="ep-seg" role="group" aria-label="Period">` with buttons `6M`, `1Y`, `3Y`, `Max` (`aria-pressed`, Max pressed by default); l.193 comment "zoom slider (period presets above set it too)".
- App: `PerformanceSection.tsx:84-97` has no period selector; zoom only via the ECharts slider/inside zoom (`PerformanceChart.tsx:56-59`).
- Fix: Add the 6M/1Y/3Y/Max segmented control that sets the dataZoom range (presentation only).
- Visual: confirmed (no 6M/1Y/3Y/Max control).

**PF-04** | wrong copy / wrong style | high
- Design: `Main.dc.html` l.117-122: ghost small button with grid icon `Show as table` (`ep-btn ep-btn-ghost ep-btn-sm`, `aria-pressed="false"`); in table mode it becomes `Show as chart` with a line-chart icon (`aria-pressed="true"`).
- App: `PerformanceSection.tsx:92-94`: `<Button variant="secondary">Table view</Button>`, fixed label, no icon, secondary (filled) style.
- Fix: Ghost small button, icon, label toggling "Show as table" / "Show as chart".
- Visual: confirmed (filled light-blue "Table view" button, no icon; state-wallet-performance-table.png shows the label still reads "Table view" in table mode).

**PF-05** | wrong style/token, wrong copy | low
- Design: `Main.dc.html` l.110: `<span class="ep-age" title="Latest quote stored">` with clock icon, text `Prices as of 21 nov, 18:35` (no year, no age suffix); `.ep-age` = 24px high, muted bg, `--border`, radius-sm.
- App: `PerformanceSection.tsx:87-91` uses `components/DataAgeBadge.tsx:39-53`: no icon, text `Prices as of 21 nov 2026, 18:35 · 3 h old`, transparent bg (`DataAgeBadge.tsx:23-24`).
- Fix: Render the data-age chip as `.ep-age` (clock icon, muted bg, "Prices as of d mmm, HH:MM"); shared with the D04 audit.
- Visual: confirmed (chip reads "Prices as of 28 nov 2026, 17:06 · just now" / "· 1 min old", bordered, transparent, no clock icon).

### Widget 1.2: Figure tiles (also the legend)

**PF-06** | missing element | high
- Design: `Main.dc.html` l.126-143: a 3-column figures row (`grid-template-columns:repeat(3,1fr)`, top border, vertical dividers) that "also act as the legend, and stay visible in table view":
  1. swatch (solid `--chart-1` line, 2.25) + `Portfolio value`, figure `€ 109.483,00` (`.ep-fig` 24px/600), caption `on 21 nov 2026`;
  2. swatch (stepped `--foreground` line, 1.75) + `Net invested`, figure, caption `Buys minus sales, fees included`;
  3. swatch (gain-tinted box) + `Difference`, figure `+€ 24.818,35` in `--gain`, caption `+29,31% on net invested`.
- App: none. `PerformanceSection.tsx` renders no figures at all; the only legend is ECharts' `legend: { top: 0 }` (`PerformanceChart.tsx:45`).
- Fix: Add the three figure tiles from the last point (`value`, `net_invested`, `difference`, `difference_pct`, `date`; all in the API) and keep them in table view; colour Difference gain/loss by sign.
- Visual: confirmed (no figure tiles in either view).

### Widget 1.3: Performance chart

**PF-07** | wrong style/token | high
- Design: `Main.dc.html` l.178: Portfolio value line `stroke:var(--chart-1)` (#1f6fb2), `stroke-width:2.25`, round joins.
- App: `PerformanceChart.tsx:61-68`: no colour set (ECharts 6 default palette, first colour #5070dd), `lineStyle: { width: 1.5 }`.
- Fix: Set colour to `--chart-1` (#1f6fb2) and width 2.25.
- Visual: corrected — the app runs ECharts 6.1.0, whose default palette is `#5070dd`, `#b6d634`, … (`node_modules/echarts/lib/visual/tokens.js:52`), not the ECharts 5 `#5470c6`/`#91cc75`; the rendered value line is that indigo `#5070dd`, thin.

**PF-08** | wrong style/token | high
- Design: `Main.dc.html` l.175-176: Net invested is a solid stepped line ("steps up with each buy, down with each sale"), `stroke:var(--foreground)` (#17212b), `stroke-width:1.75`, miter joins.
- App: `PerformanceChart.tsx:69-76`: default palette colour (#b6d634 lime, ECharts 6), `lineStyle: { width: 1.5, type: "dashed" }`, no `step`, and `sampling: "lttb"` which smooths the steps.
- Fix: Solid `--foreground` line, width 1.75, `step: "end"`, no lttb sampling on this series.
- Visual: corrected — the rendered Net invested line is lime/yellow-green (`#b6d634`, ECharts 6 default), dashed and thin, not `#91cc75`.

**PF-09** | missing element | high
- Design: `Main.dc.html` l.170-174: gain/loss fill between the two lines: `fill:var(--gain);fill-opacity:.16` where value > net invested, `fill:var(--loss);fill-opacity:.16` where below.
- App: `PerformanceChart.tsx:60-77`: no area fill.
- Fix: Add the gain/loss band between the series (two stacked/clip areas or a custom series).
- Visual: confirmed (no gain/loss band).

**PF-10** | missing element | medium
- Design: `Main.dc.html` l.148-151: legend row above the plot, right-aligned (`ep-cap` 12px): gain swatch `Value above net invested (gain)`, loss swatch `Value below net invested (loss)`.
- App: `PerformanceChart.tsx:45` ECharts default legend at top showing only the two series names.
- Fix: Replace the ECharts legend with the design's gain/loss caption legend (series legend lives in the figure tiles, PF-06).
- Visual: confirmed (ECharts legend centred above the plot with circle-on-line icons for the two series; no gain/loss legend).

**PF-11** | wrong style | medium
- Design: `Main.dc.html` l.155-161: Y axis from `€ 0` up (labels `€ 120.000`, `€ 90.000`, `€ 60.000`, `€ 30.000`, `€ 0`, 12px, #57636f, right-aligned at x=64), grid lines `--border`, baseline `--input`.
- App: `PerformanceChart.tsx:55`: `yAxis: { type: "value", scale: true }` (not zero-based), default number labels without € and with en-US comma grouping (`120,000`), default grid colour.
- Fix: Zero-based y axis, `€ 120.000` label format (nl-NL, no decimals), grid `--border`, axis line `--input`.
- Visual: corrected — labels render with en-US grouping and no euro sign (`120,000`, `100,000`, … `0`) at a 20.000 step. The axis does reach 0 in the screenshot only because the fake series contains zero values; with `scale: true` it is not guaranteed.

**PF-12** | wrong style | medium
- Design: `Main.dc.html` l.163-167: X axis shows year ticks only (`2022`, `2023`, … at 1 jan), tick marks `--input`, labels 12px #57636f.
- App: `PerformanceChart.tsx:54`: category axis of raw ISO dates (`2026-11-21`), ECharts default interval.
- Fix: Time axis (or category with formatter) labelled by year, ticks at year starts.
- Visual: confirmed (ISO date labels `2020-01-02`, `2020-07-23`, … every ~200 days).

**PF-13** | missing element | medium
- Design: `Main.dc.html` l.179-186: end-of-series annotation: filled dots (r 3.5) on the last value (`--chart-1`) and last net invested (`--foreground`), a bracket in `--muted-foreground`, label `+€ 24.818,35` (13px/600, `--gain`) and `+29,31%` (12px muted) at the right edge (plot ends at x=960 of 1096, leaving room).
- App: `PerformanceChart.tsx:44` grid `right: 24`; no end markers or labels (`showSymbol: false`).
- Fix: Add markPoints on the last points and a right-edge gap label coloured by sign; widen the right grid margin.
- Visual: confirmed (no end dots, bracket or gap label).

**PF-14** | wrong style | medium
- Design: `Main.dc.html` l.187-192: hover state = dashed vertical crosshair (`--muted-foreground`, dasharray 3 3) and hollow white markers (r 4.5) on both lines in the series colours.
- App: `PerformanceChart.tsx:46-53`: `trigger: "axis"` with ECharts default axis pointer (solid line) and default emphasis symbols.
- Fix: `axisPointer: { type: "line", lineStyle: { type: [3,3], color: muted-foreground } }`, hollow emphasis symbols.
- Visual: not visible (no hover state captured).

**PF-15** | wrong structure / wrong style | high
- Design: `Main.dc.html` l.206-212: tooltip card (popover bg, 1px `--border`, `--radius-md`, `--shadow-md`, 252px, padding 10/12, 13px): bold date `29 sep 2022`; rows with a line swatch + `Portfolio value` / `Net invested` and right-aligned tabular amount; a separated (border-top) bold `Difference` row with amount and % coloured `--loss`/`--gain`: `−€ 2.380,95 (−13,86%)`.
- App: `PerformanceChart.tsx:26-34`: plain text joined by `<br/>`: `Portfolio value: € …`, `Net invested: € …`, `Difference: € −2.380,95 (−13,86%)`; no swatches, no alignment, no divider, no gain/loss colour, ECharts default tooltip box.
- Fix: Return HTML in the formatter matching the design card (swatches, two-column rows, divider, coloured difference).
- Visual: not visible (no tooltip captured).

**PF-16** | wrong copy (number format) | medium
- Design: `Main.dc.html` l.140, l.184, l.211: signed money puts the sign before the euro sign: `+€ 24.818,35`, `−€ 2.380,95`.
- App: `lib/format.ts` `formatSignedMoney` (comment: `"€ +900,00"`) used in `PerformanceChart.tsx:32` gives `€ +24.818,35` / `€ −2.380,95`.
- Fix: Format signed money as `{sign}€ {amount}`; cross-cutting with other audits.
- Visual: not visible in the chart (tooltip not captured); the same `formatSignedMoney` output `€ +731,80` is visible in the Holdings cells on the same screenshot.

**PF-17** | wrong style | medium
- Design: `Main.dc.html` l.193-203: zoom slider 32px high, `--muted` bg + `--border`, mini overview line in `--chart-zoom` (#c9d1da), selection `--primary` at 6% fill with `--primary` stroke, white 8×22 handles with `--input` stroke; below it start date `3 jan 2022` (left), end date `21 nov 2026` (right) and the hint `Drag the handles or use the period buttons to zoom` (centre), 12px #57636f.
- App: `PerformanceChart.tsx:58`: `{ type: "slider", height: 24, bottom: 16 }`, ECharts default styling and default handle labels (ISO dates), no hint text.
- Fix: Style the slider per design (height 32, colours, handles) and add the date labels and hint.
- Visual: confirmed (default ECharts slider, ~24px, blue-tinted selection, no date captions or hint).

**PF-18** | wrong style | low
- Design: `Main.dc.html` l.147, l.152: chart area padding `12px 20px 16px`, SVG height 372 (plot 16 to 268, slider 316 to 348, captions to 366).
- App: `PerformanceChart.tsx:86`: `h-80` (320px), `grid: { top: 40, bottom: 72 }`.
- Fix: Match the chart height and padding (about 372px incl. slider).
- Visual: confirmed (chart incl. slider ~300px tall vs design ~372px).

**PF-19** | wrong copy | low
- Design: `Main.dc.html` l.152: `aria-label="Line chart of portfolio value and net invested, one point per day from 3 jan 2022 to 21 nov 2026. On 21 nov 2026 portfolio value is 109.483,00 euro and net invested is 84.664,65 euro, a difference of plus 24.818,35 euro. Use Show as table for every value."`
- App: `PerformanceChart.tsx:85`: `aria-label="Portfolio value and Net invested over time"`.
- Fix: Build the descriptive aria-label from the first/last points.
- Visual: not visible (aria-label).

**PF-20** | wrong style/token | medium (cross-cutting)
- Design: `tokens.css`: `--gain: #157a3e`, `--loss: #b1361e`, `--chart-1: #1f6fb2`, `--chart-zoom: #c9d1da`, `--foreground: #17212b`, `--font-sans: "IBM Plex Sans"`.
- App: `index.css:38-39` `--gain: oklch(0.52 0.11 160)`, `--loss: oklch(0.55 0.17 27)`; no `--chart-1` or `--chart-zoom` token (`index.css:46-51` has `--series-*` with different values); `index.css:54-56` font Inter.
- Fix: Adopt the D00 token values/names used by this design (chart-1, chart-zoom, gain, loss, IBM Plex); likely shared with the tokens audit.
- Visual: confirmed (app text renders in Inter, design in IBM Plex Sans; chart colours as PF-07/PF-08). Gain/loss colours are not visible in this slice's app shots.

### Widget 1.4: Performance as table

**PF-21** | wrong structure / wrong style | high
- Design: `Main.dc.html` l.216-235: table inside the card under a top border, `ep-table ep-dense` (muted header row 36px, 12px muted header text, 40px rows, row hover `--accent`), first/last cells padded 20px; hidden caption `Portfolio value and net invested per day in euro, newest first. Weekends and holidays carry the last close forward.`
- App: `PerformanceSection.tsx:27-46`: plain `w-full text-sm` table, `py-1` rows, no header background, no caption (aria-label `Performance, newest first`).
- Fix: Use the design table styling (ep-table dense) and the caption.
- Visual: corrected — besides the missing muted header row, app header cells are 14px bold in foreground colour (`<th>` defaults), not 12px regular muted; rows are ~29px vs 40px; the table is not inside a card.

**PF-22** | wrong copy | medium
- Design: `Main.dc.html` l.222-224: headers `Date` (sortable button with chevron, `aria-sort="descending"`), `Portfolio value`, `Net invested`.
- App: `PerformanceSection.tsx:30-32`: `Date` (not a sort button, no aria-sort), `Value`, `Net invested`.
- Fix: Rename `Value` to `Portfolio value`; make Date a sort toggle with aria-sort.
- Visual: confirmed (headers `Date` / `Value` / `Net invested`, no sort chevron).

**PF-23** | wrong structure | high
- Design: `Main.dc.html` l.236-241: pager: `1–10 of 1.784 days` (left), `Page 1 of 179` plus outline small `Previous` / `Next` buttons with chevrons (right); 10 rows per page.
- App: `PerformanceSection.tsx:14, 47-55`: 30 rows then a `Show more` outline button that appends 30 more.
- Fix: Replace "Show more" with the paged pager (10 per page, range text, page n of m, Previous/Next).
- Visual: confirmed (30 rows then a centred outline `Show more`).

**PF-24** | needs backend | medium
- Design: `Main.dc.html` l.229: date cell shows a `carried forward` caption (`ep-cap`) on days whose value uses a carried-forward close (weekends, holidays, e.g. `21 nov 2026` and `14 nov`/`15 nov 2026`).
- App: `PerformanceSection.tsx:39` shows only the date. API: `PerformancePointResponse` (`openapi.json`) has `date, value, net_invested, difference, difference_pct`; no carry-forward flag.
- Fix: needs backend (`portfolio`): add e.g. `carried_forward: bool` to `PerformancePointResponse`; then render the caption.
- Visual: confirmed (no "carried forward" caption on any row).

**PF-25** | missing element | medium
- Design: `Main.dc.html` l.126 comment and l.127-143: the figure tiles stay visible in table view.
- App: no tiles at all (see PF-06); table replaces the chart only.
- Fix: Covered by PF-06; ensure the tiles render in both views.
- Visual: confirmed.

### Widget 1.5: States

**PF-26** | missing state | high
- Design: `Main.dc.html` l.77-90 (`Wallet-loading`): Performance card skeleton in final shape: h2 `Performance` + 280px subtitle skeleton; header skeletons (170×24 chip, 176×34 segmented control, 120×32 button); three figure tiles with label/value skeletons and dividers; 280px chart skeleton and 32px slider skeleton. Holdings also as a skeleton table (l.91-96).
- App: `PerformanceSection.tsx:99-101`: text `Loading performance…`; `WalletPage.tsx:118`: text `Loading holdings…`; only the lazy chart chunk has a pulse block (`PerformanceSection.tsx:137`).
- Fix: Render the skeleton card in the final layout while `performance.isPending`.
- Visual: confirmed (state-loading-wallet.png: "Loading performance…" and "Loading holdings…" text; design keeps the header buttons as skeletons too).

**PF-27** | wrong structure (empty state) | high
- Design: `Main.dc.html` l.64-75 and `canvas.json` note "Empty wallet: the page-level empty state ("No transactions yet") already covers it, so the Performance section is not drawn." The page shows one `ep-card` / `ep-empty`: wallet icon tile, h2 `No transactions yet`, text `Import your history from DEGIRO or Interactive Brokers, or add a transaction by hand. The performance chart starts at your first transaction.`, buttons `Import CSV` (default, upload icon) and `Add transaction` (outline, plus icon). Header meta `Nothing recorded yet`.
- App: `PerformanceSection.tsx:107-123` still draws the Performance heading plus its own card: `No transactions yet` / `Add a transaction by hand, or bring your history in with Import.` (inline text links); then `WalletPage.tsx:40-47` draws a second Holdings card with another empty message, then Transactions.
- Fix: When there are no transactions, hide the Performance section and show the single page-level empty card with the design copy and two buttons (coordinate with the D05 Wallet audit).
- Visual: confirmed (empty-wallet.png: three separate cards for Performance, Holdings and Transactions; left-aligned text with inline links, no icon, no buttons; header keeps "What you hold…" instead of "Nothing recorded yet").

**PF-28** | extra element | low
- Design: no artboard shows a missing-prices message in the Performance section.
- App: `PerformanceSection.tsx:126-131`: amber text `No price for {names} on some days, so it adds nothing to those days.` (`text-amber-900`, not a DS alert).
- Fix: Keep (spec 06 decision 4 lists `missing_prices`), but restyle as a DS `ep-alert-warning`; owner to confirm since the design is silent.
- Visual: confirmed (amber/brown sentence between the header and the chart, also in table view).

### Widget 1.6: Entry point to Box 3 on the Wallet header

**PF-29** | wrong style | medium
- Design: `Main.dc.html` l.54: `<a class="ep-btn ep-btn-ghost" href="Box3.dc.html">` with a document icon, label `Box 3 estimate`, first in the header button row (before `Import CSV`, `Add transaction`).
- App: `WalletPage.tsx:103-105`: a plain text link (`text-sm text-primary underline-offset-4 hover:underline`), no icon.
- Fix: Render as a ghost button with the document icon.
- Visual: confirmed (plain blue text link "Box 3 estimate", no icon; followed by a "Manage symbols" link, D05 scope).

---

## Screen 2: Box 3 estimate (`/box3`)

### Widget 2.1: Page header

**BX-01** | missing element | high
- Design: `Box3.dc.html` l.57: breadcrumb `<div class="ep-crumbs"><a href="Main.dc.html">Wallet</a><span>/</span><span>Box 3 estimate</span></div>` above the h1.
- App: `features/box3/Box3Page.tsx:193-197`: a separate paragraph link `Back to the Wallet` below the header; `features/shell/PageHeader.tsx:4-21` has no breadcrumb slot.
- Fix: Add a breadcrumb `Wallet / Box 3 estimate` to the header and drop the "Back to the Wallet" link.
- Visual: confirmed (no breadcrumb; underlined "Back to the Wallet" paragraph under the header).

**BX-02** | wrong style/token, wrong structure | high
- Design: `Box3.dc.html` l.59-60: `Estimate` badge right next to the h1, `ep-badge ep-badge-info` (`--status-info-subtle` bg, `--status-info-text`, `--status-info-border`, 22px, info-circle icon).
- App: `Box3Page.tsx:12-18, 172`: `EstimateBadge` is amber (`bg-amber-100 text-amber-900`), no icon, no border, placed in the actions area on the right next to the year picker.
- Fix: Info-blue badge with icon, inline after the h1.
- Visual: confirmed (amber "Estimate" chip at the top right, left of the year label).

**BX-03** | wrong copy | medium
- Design: `Box3.dc.html` l.62-64: header meta line (13px muted): filled `Holdings on 1 jan 2026 · Prices: last close on or before that date`; missing `Tax year 2027 · No rates set`; loading a 300px skeleton.
- App: `Box3Page.tsx:169`: fixed description `What your Box 3 tax would be, from your holdings on 1 January.`
- Fix: Replace with the state-dependent meta line (uses `value_date`, `no_tax_reason`).
- Visual: confirmed (fixed description in every state, incl. missing rates and loading).

**BX-04** | wrong copy / wrong style | medium
- Design: `Box3.dc.html` l.67-70: label `Tax year` (`ep-small ep-muted`, `id="yr-l"`) and a 120px `ep-select` (36px, `--input` border, radius-md, shadow-xs, up/down chevron icon, tabular nums).
- App: `Box3Page.tsx:173-189`: label `Year`, native `<select className="rounded-md border bg-background px-2 py-1">`.
- Fix: Label "Tax year"; DS select styling at 120px.
- Visual: confirmed (label "Year", native select ~72px wide with the browser chevron).

**BX-05** | wrong structure | medium
- Design: `Box3-missing` (`Box3.dc.html` renderVals `year = missing ? '2027'`, canvas title "2027 missing rates", meta "Tax year 2027"): the picker offers next year (2027 while today's data ends 21 nov 2026).
- App: `Box3Page.tsx:141-145, 163`: `yearsFor` ends at `new Date().getFullYear()`; next year is only reachable by URL (`router.tsx:69-72` accepts up to current + 1).
- Fix: Offer years up to next year in the picker.
- Spec conflict: `docs/specs/07-box3-tax-estimate.md:107` "The year picker offers every year from the year of the first transaction to the current year."
- Visual: not visible (picker closed in every shot; 2027 not shown).

### Widget 2.2: Notices

**BX-06** | missing element | high
- Design: `Box3.dc.html` l.74-80 (filled and loading): `ep-alert ep-alert-info` `role="note"` with info icon, title `This is an estimate, not a tax assessment`, body `It uses the rates you entered in Settings and covers this portfolio only. Savings, debts and a fiscal partner are not included, so the amount you actually owe can differ.`
- App: none in `Box3Page.tsx`.
- Fix: Add the info alert above the content. (See BX-24 for the "fiscal partner" wording.)
- Visual: confirmed (no info notice in any state).

**BX-07** | wrong structure / wrong copy | high
- Design: `Box3.dc.html` l.81-87 (missing): `ep-alert ep-alert-warning` `role="status"`, warning-triangle icon, title `No Box 3 rates for 2027 yet — add them in Settings`, body `The app never reuses another year's rates, so there is no estimate until you add the deemed return, tax-free allowance and rate for 2027.`, right-aligned outline small button `Add rates for 2027`.
- App: `Box3Page.tsx:206-214`: one amber paragraph `No Box 3 rates for {year} yet — add them in Settings. No tax is shown.` with an inline link; no icon, no box, no body, no button.
- Fix: DS warning alert with title, body and "Add rates for {year}" button to Settings (taxation section).
- Visual: confirmed (single amber sentence with inline link; no box, icon, body or button).

**BX-08** | wrong style | low
- Design: no price-missing artboard; DS alerts are `ep-alert-*` boxes.
- App: `Box3Page.tsx:215-221`: price-missing message is plain `text-amber-900` paragraph with `role="alert"`.
- Fix: Restyle as `ep-alert-warning` (state not designed; owner to confirm copy).
- Visual: not visible (no unpriced holding in the fake data).

### Widget 2.3: Layout

**BX-09** | wrong structure | high
- Design: `Box3.dc.html` l.89-92, 165, 197: 12-column `ep-grid` (gap 16): left `span-7` column holds the "Value on 1 jan" table card then the "Rates for {year}" card; right `span-5` holds the "Calculation" card, top-aligned.
- App: `Box3Page.tsx:222-223`: full-width table then a full-width Calculation card stacked below (`mt-6`).
- Fix: Two-column 7/5 grid as designed.
- Visual: confirmed (table and Calculation card stacked full width).

### Widget 2.4: Value on 1 January table

**BX-10** | wrong structure | high
- Design: `Box3.dc.html` l.94-98: table in `ep-table-wrap` (bordered card) with a 52px toolbar: h2 `Value on 1 jan 2026` and right note `Value = shares × price used`; `ep-table` styling (muted 36px header, 48px rows, `--border` rules).
- App: `Box3Page.tsx:93-137`: bare `w-full text-sm` table, no card, no visible heading (only `aria-label="Holdings on 1 January {year}"`), no note, `py-1` rows.
- Fix: Card-wrapped table with toolbar heading and note, DS table styling.
- Visual: corrected — also the header cells are 14px bold in foreground colour (not 12px muted on a muted 36px band), rows ~49px with `py-1`, and the table sits on the page background without a card or toolbar.

**BX-11** | wrong copy | medium
- Design: `Box3.dc.html` l.101-106: headers `Symbol`, `Shares`, `Price used`, `Value`.
- App: `Box3Page.tsx:96-99`: `Symbol`, `Shares`, `Last close on or before 1 Jan`, `Value`.
- Fix: Header "Price used" (the rule goes in the page meta line, BX-03).
- Spec conflict: `docs/specs/07-box3-tax-estimate.md:102` "The approved D07 design labels the column "Price on first trading day". That is a design deviation; the screen labels it "Last close on or before 1 Jan"." (Note: the approved artboard actually says `Price used`, and states the rule as `Prices: last close on or before that date`, so the spec's premise is out of date.)
- Visual: confirmed.

**BX-12** | wrong structure / needs backend | high
- Design: `Box3.dc.html` l.111: symbol cell `ep-sym`: name as bold link (`<a href="#symbol"><b>{{l.name}}</b></a>`) over the ISIN in mono 11px muted.
- App: `Box3Page.tsx:105-108`: ticker (or name or id) then name in muted; no ISIN, no link. API: `Box3EstimateLineResponse` has `symbol_id, name, ticker, shares, price, price_date, value`; no `isin`.
- Fix: needs backend (`taxation`): add `isin` to `Box3EstimateLineResponse`; then render name link + ISIN.
- Visual: confirmed (ticker `FAKE.DE` in regular text over the name in muted; no bold link, no ISIN).

**BX-13** | wrong copy | low
- Design: `Box3.dc.html` l.113: price cell shows price (13px) over `close 31 dec 2025` (12px).
- App: `Box3Page.tsx:113-114`: price over the bare date `31 dec 2025` (no `close` prefix).
- Fix: Prefix the sub-line with "close ".
- Visual: confirmed (bare date under the price).

**BX-14** | wrong copy | medium
- Design: `Box3.dc.html` l.118-121: `tfoot` label `Value on 1 jan 2026`, total in the Value column; `ep-table tfoot` style (muted bg, 600, 2px `--input` top border).
- App: `Box3Page.tsx:126-135`: label `Total on 1 January`, `font-semibold` only.
- Fix: Label "Value on 1 jan {year}" and DS tfoot style.
- Visual: confirmed ("Total on 1 January", bold, no muted band or 2px rule).

**BX-15** | missing state / needs backend | high
- Design: `Box3.dc.html` l.126-134 (missing, year 2027 still ahead): the table card shows an `ep-empty`: calendar icon, h3 `No value for 1 jan 2027 yet`, `1 jan 2027 is still ahead. The holdings and their prices appear here once that date has passed.`
- App: `Box3Page.tsx:222`: always renders the table, which would be empty with a € 0,00 total for a future 1 January. API gives `value_date` but no "date not reached yet" indicator.
- Fix: Add the future-date empty state; needs backend (`taxation`): a field such as `value_date_reached: bool` (or a `no_tax_reason` value like `future_date`), since the frontend should not judge "today" itself.
- Visual: not visible (2027 is not reachable in the picker, so no future-year shot); empty-box3.png shows the same header-only table with a `€ 0,00` total the finding predicts (see BX-30V).

### Widget 2.5: Rates card

**BX-16** | missing element | high
- Design: `Box3.dc.html` l.149-163: separate card `Rates for 2026`, subtitle `Entered by you in Settings, one set per year.`, link top-right `Edit rates for 2026 in Settings` (`ep-btn-link`, 13px); `dl` in 3 columns: `Deemed return` `6,00%`, `Tax-free allowance` `€ 51.396,00`, `Tax rate` `36,00%` (dt 12px muted, dd 20px/600).
- App: no rates card. Deemed return and rate appear as rows in the calculation list (`Box3Page.tsx:59-60`, labels `Deemed return`, `Rate`); allowance appears only as a calculation row; the edit link sits at the bottom of the calculation card (`Box3Page.tsx:79-83`).
- Fix: Add the Rates card (API: `rates.deemed_return`, `rates.rate`, `rates.allowance_per_person` / `household_allowance`) with the edit link top-right.
- Visual: confirmed (no Rates card; edit link at the bottom of Calculation).

**BX-17** | missing state | high
- Design: `Box3.dc.html` renderVals `rates` (missing): the Rates card still shows with all three values `Not set` (muted), link `Add rates for 2027 in Settings`.
- App: `Box3Page.tsx:33-34`: `if (!rates) return null;` so nothing about rates renders, only the amber line.
- Fix: Render the Rates card with "Not set" values and the "Add rates for {year} in Settings" link when `rates` is null.
- Visual: confirmed (state-box3-missing-rates.png / desktop-box3.png: nothing about rates beyond the amber line).

### Widget 2.6: Calculation card

**BX-18** | wrong structure | high
- Design: `Box3.dc.html` l.168-181: card `Calculation` with subtitle formula `(Value on 1 jan − tax-free allowance, at least € 0) × deemed return × rate`, then an `<ol>` of 4 numbered steps (24px circled number, title 500, sub-line muted, right amount 15px/600 with caption): `1 Value on 1 jan 2026 / Total of the holdings table / € 105.314,85 / Value`; `2 Subtract the tax-free allowance / € 105.314,85 − € 51.396,00, never below € 0 / € 53.918,85 / Base`; `3 Apply the deemed return / € 53.918,85 × 6,00% / € 3.235,13 / Deemed return`; `4 Apply the tax rate / € 3.235,13 × 36,00% / € 1.164,65 / Tax`.
- App: `Box3Page.tsx:42-78`: heading `Calculation` + badge, then a flat `dl` of label/value rows: `Value on 1 January`, `Allowance`, `Box 3 base`, `Deemed return` (as %), `Rate` (as %), `Estimated tax`; no formula subtitle, no numbered steps, no sub-lines showing the operation, no captions.
- Fix: Rebuild as the 4-step list with formula subtitle, operation sub-lines and captions.
- Visual: confirmed (flat label/value list).

**BX-19** | needs backend | high
- Design: `Box3.dc.html` renderVals step 3 amount `€ 3.235,13` (base × deemed return, labelled `Deemed return`), used again in step 4's sub-line `€ 3.235,13 × 36,00%`.
- App/API: `Box3EstimateResponse` has `value_on_1_january`, `household_allowance`, `base`, `household_tax`, `owners_share`; no deemed-return amount. The frontend may not compute it (no business logic in the UI).
- Fix: needs backend (`taxation`): add e.g. `deemed_return_amount` (base × deemed return, rounded for display) to `Box3EstimateResponse`.
- Visual: confirmed (no deemed-return amount anywhere).

**BX-20** | wrong structure / wrong style | high
- Design: `Box3.dc.html` l.182-188: result box (`--muted` bg, `--border`, radius-lg, padding 16): left `Estimated tax 2026` (600) + info `Estimate` badge, note `Estimate only, not an assessment`; right amount 28px/36px 600.
- App: `Box3Page.tsx:61-67`: `Estimated tax` is a `strong` row in the list (14px semibold), no year, no box, no note; the Estimate badge is in the card heading instead (`Box3Page.tsx:46`).
- Fix: Add the result box with the year, badge, note and large amount; remove the badge from the heading.
- Visual: confirmed ("Estimated tax" is a bold list row; badge in the card heading).

**BX-21** | missing element | medium
- Design: `Box3.dc.html` l.189: help line (`ep-help`, 12px muted) `Check by hand: (105.314,85 − 51.396,00) × 6,00% × 36% = 1.164,65. Steps are shown rounded to cents; the tax is rounded once, at the end.`
- App: none.
- Fix: Add the check-by-hand line from API figures.
- Visual: confirmed.

**BX-22** | missing state | high
- Design: `Box3.dc.html` renderVals (missing): Calculation card still shown; steps titled as usual with sub-lines `Not available yet` / `Needs the 2027 rates`, amounts `—` (muted); result `No estimate` (muted), note `Add the 2027 rates to get one`; help `No tax is shown for a year without rates.`
- App: `Box3Page.tsx:34`: no Calculation card at all when `rates` is null.
- Fix: Render the calculation card in its "no rates" form.
- Visual: confirmed (no Calculation card when rates are missing).

**BX-23** | wrong copy | low
- Design: `Box3.dc.html` uses `1 jan 2026` / `1 jan 2027` throughout (step 1, table title, footer, meta).
- App: `Box3Page.tsx:49, 98, 129, 218` use `1 January` / `1 Jan`.
- Fix: Use `1 jan {year}` (nl-NL short date style) as in the design.
- Visual: confirmed ("Value on 1 January", "Total on 1 January", "Last close on or before 1 Jan").

**BX-24** | extra element | medium
- Design: `Box3.dc.html`: no fiscal-partner rows; the info notice (l.78) says `Savings, debts and a fiscal partner are not included`.
- App: `Box3Page.tsx:53, 63, 68-77`: rows `Allowance × 2 (fiscal partner)`, `Estimated household tax`, `Your estimated share ({allocation})`, `Your allocation`.
- Fix: Owner decides; if the partner stays, the design needs partner steps and the notice copy must change.
- Spec conflict: `docs/specs/07-box3-tax-estimate.md:94` "Fiscal partner (Q3): modelled … The estimate shows the household figures and the owner's share." and `:111` "the fiscal-partner and allocation fields in … the D07 calculation card".
- Visual: not visible (fake data has no fiscal partner, so only "Allowance" shows).

### Widget 2.7: Loading state

**BX-25** | missing state | high
- Design: `Box3.dc.html` l.136-143, 144-148, 198-206 (`Box3-loading`): skeletons in final shape: value table card (170px title skeleton, 5 row bars), Rates card (140px title, three 44px tiles), Calculation card (real `Calculation` h2, 360px subtitle bar, 4 step rows with circle + bars + 90px amount, 80px result block); info notice still shown; meta line skeleton.
- App: `Box3Page.tsx:198`: text `Loading estimate…`.
- Fix: Render the designed skeleton layout while loading.
- Visual: confirmed (state-loading-box3.png: header, "Back to the Wallet" and "Loading estimate…"; the design keeps breadcrumb, badge, picker and the info notice during loading).

**BX-26** | wrong style | low
- Design: `Box3.dc.html` l.144-148 etc.: skeletons use `--skeleton` (#e6eaef), radius-sm.
- App: no skeleton component used on this page (`components/ui/skeleton.tsx` exists but is unused here).
- Fix: Use the Skeleton component with the `--skeleton` token for BX-25.
- Visual: confirmed (no skeletons).

### Visual check: new findings

**PF-30V** | extra element | low
- Images: `performance--Wallet-empty.png` vs `empty-wallet.png`.
- Design: the empty Wallet header has no actions at all (meta `Nothing recorded yet`); the only buttons are `Import CSV` / `Add transaction` inside the empty card, and no Box 3 entry is shown.
- App: `features/wallet/WalletPage.tsx:100-109` always renders the header actions, so the empty Wallet still shows the `Box 3 estimate` link (plus `Manage symbols` and `Add transaction`), leading to a Box 3 page with a header-only table (BX-30V).
- Fix: Hide the header actions, including the Box 3 entry, while there are no transactions (with PF-27, coordinate with D05).

**PF-31V** | wrong style/token | low
- Images: `performance--Main.png` vs `desktop-wallet.png`.
- Design: axis labels, legend and slider captions 12px IBM Plex Sans in `--muted-foreground` (#57636f).
- App: `features/wallet/PerformanceChart.tsx:42-59` sets no `textStyle`, `axisLabel` or `legend.textStyle`, so canvas text uses ECharts' default sans-serif and grey (#6e7079-ish), visibly different from the page font.
- Fix: Set `textStyle: { fontFamily: var(--font-sans), color: --muted-foreground, fontSize: 12 }` (read from CSS tokens) on the chart.

**BX-27V** | wrong state (navigation) | medium
- Images: `performance--Box3.png` / `performance--Box3-missing.png` / `performance--Box3-loading.png` vs `state-box3-with-rates.png` / `state-box3-missing-rates.png` / `state-loading-box3.png`.
- Design: on the Box 3 page the sidebar keeps `Wallet` highlighted (it is a sub-page of the Wallet; breadcrumb `Wallet / Box 3 estimate`).
- App: no sidebar item is active on `/box3`; `features/shell/AppShell.tsx:28-30` uses `activeOptions={{ exact: true }}` on `/wallet`, and `/box3` is not nested under it.
- Fix: Mark `Wallet` active for `/box3` (non-exact match or an explicit `activeFor` list on the nav item).

**BX-28V** | wrong copy (number format) | medium
- Images: `performance--Box3.png` vs `state-box3-with-rates.png`.
- Design: rates always show two decimals: `6,00%`, `36,00%` (Rates card and step sub-lines).
- App: `Rate` shows `36%` (and a deemed return would show `6%` when the API sends `0.06`): `lib/format.ts:144` `formatFraction` strips trailing zeros, used at `features/box3/Box3Page.tsx:59-60`.
- Fix: Format Box 3 rates with at least two decimals (pad the exact text, no float), keeping extra digits the API sends.

**BX-29V** | wrong layout | low
- Images: `performance--Box3.png` vs `state-box3-with-rates.png` (same on the Wallet pair).
- Design: the header actions (year picker; Wallet buttons) are aligned to the bottom of the title block (level with the meta line), the picker preceded by the muted `Tax year` label.
- App: `features/shell/PageHeader.tsx:14` `items-start`, so the Estimate chip, label and select sit level with the h1 at the top right.
- Fix: Align header actions to the end (`items-end`) per the design; shared with the D02 shell audit.

**BX-30V** | missing state | medium
- Images: `empty-box3.png` (no design counterpart; nearest designed pattern `performance--Box3-missing.png`, the table card's `ep-empty`).
- Design: when the value table has nothing to list, the card shows an `ep-empty` (icon, h3, one line) instead of rows.
- App: with no holdings `features/box3/Box3Page.tsx:90-139` renders a header-only table with `Total on 1 January € 0,00`; columns spread oddly (Shares header drifts left) and nothing explains why it is empty.
- Fix: Render an empty state in the table card when `lines` is empty (copy to agree with the owner, e.g. "No holdings on 1 jan {year}"); together with BX-15.

---

## Not applicable / no design

- Dark theme: the design defines none (`tokens.css` has only `:root`; `bundle.css` has no dark rules). Not audited.
- Phone width: the design is desktop-only (D07 prompt: "desktop-only"); artboards are 1440px. Not audited.
- Stale prices: no artboard shows the stale variant; DS has `.ep-age-stale` (warning colours). App's stale badge (`DataAgeBadge.tsx:45`) uses amber Tailwind colours instead of `--status-warning-*`; not reported as a finding since no artboard draws it.
- Error states (`Could not load performance.` / `Could not load the estimate.`): not in the design.

## Needs backend (summary)

- PF-24 (`portfolio`): `PerformancePointResponse.carried_forward` for the "carried forward" table caption.
- BX-12 (`taxation`): `Box3EstimateLineResponse.isin`.
- BX-15 (`taxation`): an indicator that 1 January of the year has not been reached (e.g. `value_date_reached` or a new `no_tax_reason`).
- BX-19 (`taxation`): `Box3EstimateResponse.deemed_return_amount` (base × deemed return).

## Spec conflicts (summary)

- BX-05: picker range; spec 07 l.107 "to the current year" vs design showing 2027.
- BX-11: price column label; spec 07 l.102 "Last close on or before 1 Jan" vs design "Price used".
- BX-24: fiscal partner; spec 07 l.94 / l.111 vs design (no partner; notice says partner not included).
- D07 spec l.19 "An empty state when there are no transactions" under the Performance section is satisfied by the design's page-level empty state (canvas note), so PF-27 is not a conflict.

## Could not verify

- Exact ECharts default rendering: resolved by the visual check (ECharts 6.1.0 palette `#5070dd`/`#b6d634`; `lib/useEchart.ts` calls `init(host, undefined, …)`, no theme). Axis pointer and tooltip look remain unseen.
- Whether the API returns weekend/holiday points (assumed yes from spec 06 l.20); the carried-forward flag is absent either way.
- What `GET /box3/estimates/{year}` returns for a future year (assumed empty `lines`, `value_on_1_january` 0).
- The "Box 3 estimate" Wallet header and Holdings table are shared with the D05 audit; only the Box 3 entry button and the performance part of the empty state are reported here.
