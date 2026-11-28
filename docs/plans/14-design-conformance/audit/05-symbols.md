# Design-conformance audit 05: Symbols list, symbol search, basic Symbol page

## Visual check

Rendered design artboards (`designshots/`) compared with 1440px screenshots of the built app (`shots/`, fake data), region by region:

| Design image | App image(s) |
| --- | --- |
| symbols--SymbolsEmpty.png | desktop-symbols.png (query empty, 3 symbols), empty-symbols.png (no symbols) |
| symbols--SymbolsSearching.png | none for the searching state (state-loading-symbols.png is the list loading state; used only for skeleton styling) |
| symbols--Main.png (results) | desktop-symbols-search-results.png |
| symbols--SymbolsNoResults.png | state-symbols-no-results.png |
| symbols--SymbolsAdded.png | state-symbols-results-added.png (shows "already added" results, not the just-added moment) |
| symbols--Symbol.png | desktop-symbol-fake-world-fund.png, desktop-symbol-fake-growth-fund.png, desktop-symbol-fake-steady-fund.png; state-loading-symbol.png for skeleton styling |
| symbols--SymbolBackfilling.png | none |
| symbols--SymbolStale.png | none |

phone-symbols.png and phone-symbol-fake-world-fund.png were not compared: the design is desktop only.

Results for the 51 existing findings: 35 confirmed, 12 not visible, 4 corrected (SY-31, SY-33, SY-45, SY-49), 0 removed as wrong. New findings: 7 (SY-52V to SY-58V).

Design states with no app image, so their findings remain source-only: searching skeleton (SY-12), the just-added toast and highlighted row (SY-21, SY-28, the backfilling badge in SY-27), non-EUR result rows (SY-19, the error badge in SY-17), Symbol backfilling (SY-40, SY-46, SY-48 while backfilling) and Symbol stale (SY-38 stale chip, SY-39). No error state appears on either side.

Design: https://claude.ai/artifact/WoTTmX77vSAFoB3T1KS5iJ (version 1795865851-46b0). Artboards read: `Main.dc.html` (variants `empty`, `searching`, `results`, `none`, `added`, rendered by `SymbolsEmpty`, `SymbolsSearching`, `SymbolsNoResults`, `SymbolsAdded` and the `results` default), `Symbol.dc.html` (variants `normal`, `backfilling`, `stale`, rendered by `SymbolBackfilling`, `SymbolStale`), `canvas.json`, `ds/etf-planner/tokens.css`, `ds/etf-planner/bundle.css`.

Code read: `frontend/src/features/marketdata/{SymbolsPage,SymbolSearch,SymbolsTable,SymbolPage,PriceChart,SymbolsTile}.tsx`, `format.ts`, `poll.ts`, `frontend/src/features/shell/{PageHeader,AppShell,nav,paths}.ts(x)`, `frontend/src/components/DataAgeBadge.tsx`, `frontend/src/components/ui/*`, `frontend/src/lib/{format,useEchart}.ts`, `frontend/src/index.css`, `frontend/src/router.tsx`, `openapi.json`, `backend/src/app/marketdata/adapters/outbound/symbol_reader.py`, spec `docs/specs/D04-symbols-search-symbol-basic.md` (and spec 03 where relevant).

Overall: the design builds the Symbols screen from two boxes, a search card (`section.ep-card`) and an "Added symbols" table card (`div.ep-table-wrap` with a toolbar and pager). The app renders a bare input, a `<ul>` of result cards and an unframed `<table>`. Neither box exists. The Symbol page in the design puts the chart in a "Price history" card with segmented controls and status alerts. The app renders an unframed ECharts canvas with three buttons.

---

## 0. Shell and global tokens (only what this slice depends on)

### SY-01 Missing "Search symbols" nav entry
- Category: missing element. Severity: high
- Design: `Main.dc.html` sidebar footer: `<div class="foot"><ul class="ep-nav"><li><a href="#" aria-current="page"><svg …circle cx="11" cy="11" r="8"…/>Search symbols</a></li><li><a …>Log out</a></li></ul></div>`. The Symbols screen marks it `aria-current="page"`. `Symbol.dc.html` has the same entry, not current.
- App: `frontend/src/features/shell/nav.ts:12-24` has no Symbols item, and `paths.ts:2-3` `AppPath` has no `/symbols`. `AppShell.tsx:41-48` footer shows only the session identifier and `LogOutButton`. `/symbols` is reachable only through `SymbolsTile.tsx:11` (Dashboard), `wallet/WalletPage.tsx:106` and `import/MatchStep.tsx:82`.
- Fix: add a "Search symbols" link with a search icon to the sidebar footer above "Log out". Make it active on `/symbols`.
- Visual: confirmed (desktop-symbols vs SymbolsEmpty: the app footer shows only the session e-mail and a "Log out" button; no "Search symbols" item, no search icon)

### SY-02 Design tokens for this slice are missing or different
- Category: wrong style/token. Severity: high
- Design: `tokens.css` defines hex tokens, for example `--primary: #1f3d63`, `--input: #8b96a3`, `--background: #f6f7f9`. It also defines status triplets (`--status-success-subtle/-text/-border`, `--status-info-*`, `--status-warning-*`, `--status-error-*`), chart tokens (`--chart-price #17212b`, `--chart-grid #e7ebef`, `--chart-axis #8b96a3`, `--chart-zoom #c9d1da`, `--chart-zoom-fill #dbe4ee`), `--skeleton #e6eaef`, `--target-source-subtle #e9eef5` and `--font-sans: "IBM Plex Sans"…`, `--font-mono: "IBM Plex Mono"…`.
- App: `frontend/src/index.css:11-57` uses different oklch values (`--primary: oklch(0.42 0.09 240)`, `--input: oklch(0.87 0.008 250)`, which is much lighter than the design's `#8b96a3`). It has a single `--info/--success/--warning` with no subtle, text or border variants, no `--chart-*`, `--skeleton`, `--target-source-subtle` or mono font, and uses `--font-ui: "Inter"…`. Components fall back to raw Tailwind colours instead (`emerald-*` in `SymbolSearch.tsx:106`, `amber-*` in `DataAgeBadge.tsx:45` and `SymbolPage.tsx:113`).
- Fix: port the `tokens.css` values and names into `index.css`. Replace the raw emerald and amber classes with the status tokens. Load IBM Plex Sans and Mono.
- Visual: confirmed (all pairs: the app renders Inter, not IBM Plex Sans/Mono; the input border is a pale grey where the design shows a dark #8b96a3 outline)

### SY-03 Dark theme and phone width
- Category: n/a (informational, not a difference)
- Design: `tokens.css` defines only `:root` (light). `bundle.css` has no `prefers-color-scheme` or width media query, only `prefers-reduced-motion`. All artboards are 1440 px wide.
- App: light only (`index.css:4` declares a `.dark` variant but defines no dark tokens).
- Fix: none required by this design.
- Visual: not visible (informational; the design images are light desktop only)

---

## 1. Symbols screen (`Main.dc.html`)

### 1.1 Page header

#### SY-04 Header meta line replaced by a description
- Category: wrong copy / wrong structure. Severity: medium
- Design: `<header class="ep-pagehead"><div><h1 class="ep-h1">Symbols</h1><div class="meta"><span>{{countLabel}}</span><span>·</span><span class="ep-age"><svg …clock…/>Prices as of 21 nov, 18:35</span></div></div></header>`. `countLabel` is "3 symbols", or "4 symbols" after adding. `.ep-pagehead` is `align-items:flex-end; min-height:64px`. `.meta` is 13px with an 8px gap.
- App: `SymbolsPage.tsx:32-35` renders `description="The ETF listings you track. Only EUR listings can be added."`. `PageHeader.tsx:14-17` renders `items-start … pb-6` with a `<p>`. It has no count, no data-age chip and no min-height or bottom alignment.
- Fix: render the meta line "{n} symbols · [clock] Prices as of {d mmm, HH:mm}" and drop the description sentence. Give PageHeader the `ep-pagehead` layout.
- Visual: confirmed (desktop-symbols vs SymbolsEmpty: the app shows the sentence "The ETF listings you track. Only EUR listings can be added." where the design shows "3 symbols · [clock] Prices as of …")

#### SY-05 Symbol count in the header (needs backend)
- Category: needs backend. Severity: medium
- Design: "3 symbols" (`countLabel`).
- App: none. `CursorPage_SymbolView_` in `openapi.json` has only `items` and `next_cursor`, with no total. The app loads `limit: 100` (`SymbolsTable.tsx:137`), so it can count only the loaded items.
- Fix: add a `total` field to the `GET /api/v1/symbols` page (module `marketdata`), or accept a client count of loaded items.
- Visual: confirmed (no count in the app header)

#### SY-06 "Prices as of" chip in the header (needs backend)
- Category: needs backend. Severity: low
- Design: `<span class="ep-age">…Prices as of 21 nov, 18:35</span>` in the page meta. This is one list-level timestamp.
- App: none. The API has only a per-item `latest_price.as_of`. A list-level value would have to be derived on the client (newest or oldest `as_of`), which is a presentation rule the owner should confirm.
- Fix: add a list-level `prices_as_of` to `GET /api/v1/symbols` (module `marketdata`), or confirm a client-side max over items.
- Visual: confirmed (no "Prices as of" chip in the app header)

### 1.2 Search widget (card)

#### SY-07 Search is not in a card
- Category: missing element. Severity: high
- Design: `<section class="ep-card" style="padding: 20px; display: flex; flex-direction: column; gap: 16px">`, a white card with a 1px `--border`, 8px radius and `--shadow-sm`. It holds the field, then the empty, searching, no-results or results block.
- App: `SymbolSearch.tsx:91` `<section aria-label="Search symbols" className="mb-8 flex flex-col gap-3">`, with no background, border, padding or shadow.
- Fix: wrap the search in a card with 20px padding and a 16px gap.
- Visual: confirmed (desktop-symbols-search-results vs Main: the app input sits straight on the page background, no white card)

#### SY-08 No visible field label
- Category: missing element. Severity: medium
- Design: `<div class="ep-field"><label for="q">Find a listing to add</label>` (13px, weight 500).
- App: `SymbolSearch.tsx:92-95` has only `aria-label="Search by name, ticker or ISIN"`, with no visible label.
- Fix: add a visible `<label>` "Find a listing to add" tied to the input.
- Visual: confirmed (no "Find a listing to add" label above the app input)

#### SY-09 Input has no search-icon adornment
- Category: missing element. Severity: medium
- Design: `<div class="ep-adorn"><span><svg …search…/></span><input class="ep-input" … type="search" placeholder="Search by name, ticker or ISIN">`. The icon sits at left 12px, the input padding-left is 28px and its border is `--input` (#8b96a3).
- App: `SymbolSearch.tsx:92-102` is a plain `<Input>` (`components/ui/input.tsx:10`, `h-9 … border-input`) with no icon. The placeholder matches.
- Fix: add the leading search icon with padding-left 28px.
- Visual: confirmed (no leading magnifier in the app input; see also SY-54V for the extra native clear button)

#### SY-10 Missing help text under the input
- Category: missing element / wrong copy. Severity: medium
- Design: `<p class="ep-help">Add the exact listing you hold: the same fund can trade on several exchanges and in several currencies. Only EUR listings can be added.</p>` (12px, muted).
- App: no help text. A shorter variant sits in the page description instead (`SymbolsPage.tsx:34`).
- Fix: add the help paragraph under the input with this exact copy.
- Visual: confirmed (no help line under the app input)

#### SY-11 Missing "search empty" state
- Category: missing state. Severity: high
- Design: variant `empty`: `<div class="ep-empty" style="padding: 32px 24px; border: 1px dashed var(--border); border-radius: var(--radius-lg)"><div class="ic">[search icon in a 40px muted tile]</div><h2 class="ep-h3">Search to add a symbol</h2><p>Type a fund name, a ticker or an ISIN, for example “S&amp;P 500” or “XS0000FAKE01”. Matching listings appear here.</p></div>`.
- App: `SymbolSearch.tsx:116-142` renders nothing below the input when the query has fewer than 2 characters.
- Fix: render the dashed empty block with icon, heading and copy while the query is empty or too short.
- Visual: confirmed (empty-symbols and desktop-symbols vs SymbolsEmpty: nothing renders between the input and the table; the design shows the dashed "Search to add a symbol" block)

#### SY-12 Searching state is text, not a skeleton table
- Category: missing state / wrong structure. Severity: medium
- Design: variant `searching`: `<div class="ep-table-wrap" aria-busy="true"><div class="ep-toolbar"><span class="ep-small ep-muted">Searching listings…</span></div><table class="ep-table" …><thead>Fund | Exchange | Ticker | Currency | (hidden "Action")</thead>` plus 4 skeleton rows (`.ep-skel` bars, 56px rows, a 72×32 button placeholder on the right).
- App: `SymbolSearch.tsx:116-118` `<p className="text-sm text-muted-foreground">Searching…</p>`.
- Fix: render the results table frame with toolbar copy "Searching listings…" and 4 skeleton rows.
- Visual: not visible (no app image of the searching state; state-loading-symbols is the list loading state, not search)

#### SY-13 No-results state lacks the empty block and "Clear search"
- Category: missing state / wrong copy. Severity: medium
- Design: variant `none`: a dashed `ep-empty` block with a search icon tile, `<h2 class="ep-h3">No listings found for “XS0000NOPE99”</h2>`, `<p>Check the spelling, or try the ticker or part of the fund name instead. Only listings the market data provider knows can be added.</p>`, and `<button class="ep-btn ep-btn-outline ep-btn-sm"><svg …x…/>Clear search</button>`.
- App: `SymbolSearch.tsx:124-126` `<p className="text-sm text-muted-foreground">No listings found for “{q}”.</p>`, with no icon, hint copy, box or clear button.
- Fix: render the dashed empty block with heading, hint copy and a "Clear search" outline button that empties the query.
- Visual: confirmed (state-symbols-no-results vs SymbolsNoResults: one muted line "No listings found for “qqqzzz nothing”." with no box, icon, hint or "Clear search")

#### SY-14 Results are a list of cards, not a table
- Category: wrong structure. Severity: high
- Design: variant `results`: `<div class="ep-table-wrap"><div class="ep-toolbar">…</div><table class="ep-table sy-tall" style="table-layout: fixed"><thead><tr><th style="width: 34%">Fund</th><th>Exchange</th><th>Ticker</th><th>Currency</th><th class="r" style="width: 300px">(hidden "Action")</th></tr></thead>`. Rows are 56px tall (`.sy-tall td{height:56px}`), header cells are muted with a `--muted` background, and borders run between rows.
- App: `SymbolSearch.tsx:127-141` `<ul aria-label="Search results" className="flex flex-col gap-2">` of `<li className="flex … rounded-md border bg-card p-3 text-sm">` (lines 28-51).
- Fix: render the results as a bordered table with the Fund, Exchange, Ticker, Currency and action columns.
- Visual: confirmed (desktop-symbols-search-results vs Main: stacked bordered cards, no table, no header row)

#### SY-15 Missing results-count toolbar
- Category: missing element. Severity: medium
- Design: `<div class="ep-toolbar"><span class="ep-small"><b style="font-weight: 600">5 listings</b> <span class="ep-muted">for “Example S&amp;P 500”. The same fund appears once per exchange.</span></span></div>`.
- App: none.
- Fix: add the toolbar "{n} listings for “{q}”. The same fund appears once per exchange." above the results.
- Visual: confirmed (no "{n} listings for …" toolbar)

#### SY-16 Result row cell content and format
- Category: wrong structure / wrong style. Severity: medium
- Design: the Fund cell is `<div class="ep-sym"><b>{name}</b><span>{ISIN}</span></div>` (name weight 500; ISIN on its own line in IBM Plex Mono 11px, muted; the cell wraps). Exchange is `td.sy-ex` (weight 500, foreground). Ticker is `td.sy-ticker` (mono, 12px).
- App: `SymbolSearch.tsx:30-33` shows the name `font-medium`, then one line `{isin} · {exchange} · {ticker} · {currency}` in `text-xs text-muted-foreground`, with no mono font and no separate columns.
- Fix: split into cells. Name over a mono ISIN, exchange weight 500, ticker mono 12px.
- Visual: confirmed (the app shows "ZZTEST000012 · XETR · FAKEG.DE · EUR" as one muted line under the name, sans-serif)

#### SY-17 Currency is plain text, not a badge
- Category: missing element / wrong style. Severity: medium
- Design: `<span class="ep-badge ep-badge-outline">EUR</span>` for EUR. Non-EUR uses `<span class="ep-badge ep-badge-error">USD</span>` and `…CHF`, with status-error subtle background, text and border.
- App: currency appears only inside the joined text line (`SymbolSearch.tsx:32`).
- Fix: render the currency as a badge, outline when `can_add` and error style when the reason is non-EUR. The API already sends `currency`, `can_add` and `reason`.
- Visual: confirmed for EUR (plain "EUR" in the joined line, no outline badge); the non-EUR error badge is not visible (no non-EUR listing in the app data)

#### SY-18 Add button style, icon and accessible name
- Category: wrong style / wrong copy. Severity: medium
- Design: `<button class="ep-btn ep-btn-outline ep-btn-sm" aria-label="Add Example S&amp;P 500 UCITS ETF (Acc), XETRA, EUR"><svg …plus…/>Add</button>`. It is the small button (32px, 13px text, `--input` border), right-aligned in the 300px action column.
- App: `SymbolSearch.tsx:40-50` `<Button variant="outline">` at the default size (`button.tsx:16` `h-9 px-4`) with no plus icon. The aria-label is `Add ${name} on ${exchange} (${ticker})`, which names the ticker where the design names the currency.
- Fix: use the small outline button with a plus icon. Set aria-label "Add {name}, {exchange}, {currency}".
- Visual: confirmed (app "Add" is a 36px outline button without a plus icon and with the pale border); the aria-label is not visible

#### SY-19 Non-EUR reason placement and icon
- Category: wrong structure. Severity: medium
- Design: in the action cell, left of the disabled button: `<span class="sy-reason" id="r1"><svg …info circle… style="width:14px;height:14px"/>Only EUR listings can be added</span><button … disabled aria-describedby="r1" …>Add</button>`. `.sy-reason` is inline-flex, 12px, muted, nowrap, with a 12px right margin.
- App: `SymbolSearch.tsx:34-38` puts the reason in a `<p className="mt-1 text-xs …">` under the name line, with no info icon. `aria-describedby` is kept.
- Fix: move the reason next to the disabled button in the action cell with the info icon.
- Visual: not visible (no non-EUR listing in the app images)

#### SY-20 "Already added" marker is a disabled button
- Category: wrong structure / wrong style. Severity: medium
- Design: variant `added`: `<span class="ep-badge ep-badge-success"><svg …check…/>Added</span>` (status-success subtle, text and border) instead of the button.
- App: `SymbolSearch.tsx:40-50` keeps a disabled outline `<Button>` with the text "Added".
- Fix: render a success badge with a check icon when `symbol_id` is set.
- Visual: confirmed (state-symbols-results-added vs SymbolsAdded: greyed disabled "Added" buttons where the design shows a green "✓ Added" badge)

#### SY-21 Just-added confirmation is an inline banner, not a toast
- Category: wrong structure / wrong copy. Severity: high
- Design: variant `added`: `<div class="ep-toast" role="status" style="position:absolute; right:24px; bottom:24px">` with a success check icon in `--status-success`, `<b>Symbol added</b>`, `<span class="ep-muted">Example S&amp;P 500 UCITS ETF (Acc) · XETRA · EUR. Loading full price history in the background.</span>`, and a ghost icon "Close" button. The toast is 356px wide with `--shadow-md`.
- App: `SymbolSearch.tsx:70` sets the text `Added ${name} (${exchange}, ${ticker}).`. Lines 103-109 render it as `<p role="status" className="rounded-md border border-emerald-300 bg-emerald-50 …">` inline under the input.
- Fix: show a bottom-right toast with title "Symbol added", body "{name} · {exchange} · {currency}. Loading full price history in the background." and a close button.
- Visual: not visible (no app image right after an add; the inline banner and the toast cannot be compared)

#### SY-22 Add error and search provider error (no design state)
- Category: n/a (not covered by design)
- Design: no artboard shows a search provider error, a 409 "already added" error or an add failure.
- App: `SymbolSearch.tsx:111-115` and `119-123` render `<p role="alert" className="text-sm text-destructive">`.
- Fix: none from the design. The owner may want these restyled as `ep-alert ep-alert-error` to match the system (`bundle.css` defines `.ep-alert-error`).
- Visual: not visible (no error states in either image set)

### 1.3 Added-symbols widget (table card)

#### SY-23 Added-symbols table is not in a card and has no title toolbar
- Category: missing element. Severity: high
- Design: `<section><div class="ep-table-wrap"><div class="ep-toolbar"><h2 class="ep-h3" style="margin-right: auto">Added symbols</h2><span class="ep-small ep-muted">Sorted by name</span></div><table class="ep-table sy-tall" style="table-layout: fixed">…`. It has a 1px border, 8px radius, white background and a muted header row background (`.ep-table th{background:var(--muted); height:36px; font-size:12px}`).
- App: `SymbolsTable.tsx:178-193` is a bare `<table className="w-full text-left text-sm">` with `<tr className="border-b text-xs text-muted-foreground">`. It has no wrapper, heading or "Sorted by name" note.
- Fix: wrap the table in a bordered card with toolbar heading "Added symbols" and the muted note "Sorted by name".
- Visual: confirmed (desktop-symbols vs SymbolsEmpty: an unframed table on the page background, no "Added symbols" heading, no "Sorted by name", no muted header band)

#### SY-24 Columns differ
- Category: wrong structure. Severity: high
- Design: `Symbol` (34%, sortable) | `Exchange` | `Ticker` | `Last price` (right) | `As of` (right, 230px). The ISIN sits under the name, not in its own column.
- App: `SymbolsTable.tsx:123-132` `HEADINGS = ["Name","ISIN","Exchange","Ticker","Last price","Data age","Backfill","Actions"]`.
- Fix: use the five design columns. Move the ISIN under the name. Drop the Data age, Backfill and Actions columns (see SY-27 and SY-29).
- Spec conflict: D04 line 17: "Added symbols with name, ISIN, exchange, ticker, last price and data age." The design prompt (line 34) says `"as of" date`, which matches the design. Owner to confirm that "As of" satisfies "data age".
- Visual: confirmed (app headings Name | ISIN | Exchange | Ticker | Last price | Data age | Backfill | Actions)

#### SY-25 Name cell style
- Category: wrong style. Severity: medium
- Design: `<div class="ep-sym"><a href="#"><b>{name}</b></a><span>{ISIN}</span></div>`. The link is foreground colour with no underline until hover (`.ep-table a{color:var(--foreground)}`), weight 500, with a mono 11px muted ISIN below. Exchange is weight 500 and the ticker is mono 12px.
- App: `SymbolsTable.tsx:86-97` uses `className="text-primary underline-offset-4 hover:underline"` (primary blue). The ISIN is a separate plain cell and the ticker is not mono.
- Fix: foreground-coloured name link over a mono ISIN, exchange weight 500, mono ticker.
- Visual: confirmed (names in primary blue, ISIN in its own column in sans-serif, ticker not mono, exchange at normal weight)

#### SY-26 "As of" cell shows a data-age badge instead of a plain timestamp
- Category: wrong style / wrong copy. Severity: medium
- Design: `<td class="r">21 nov, 18:35</td>` is plain, right-aligned, with no year, no relative age and no border.
- App: `SymbolsTable.tsx:101-107` renders `<DataAgeBadge>`, which per `DataAgeBadge.tsx:39-52` is a bordered pill "Prices as of 21 nov 2026, 18:35 · 3 h old" (`lib/format.ts:109-119` includes the year). The cell is left-aligned.
- Fix: render the plain right-aligned "d mmm, HH:mm" (no year) in the As of column.
- Visual: confirmed (bordered pill "Prices as of 28 nov 2026, 17:06 · just now" in a left-aligned "Data age" column)

#### SY-27 Backfill shown as a column, not a badge in "As of"
- Category: wrong structure / wrong style. Severity: medium
- Design: variant `added` row: `<td class="r"><span style="display:inline-flex; gap:8px; justify-content:flex-end">21 nov, 18:35<span class="ep-badge ep-badge-info"><svg …clock…/>Backfilling history</span></span></td>`. Completed rows show no backfill text.
- App: `SymbolsTable.tsx:108-115` has a separate "Backfill" column with text "Pending", "Backfilling history", "Complete" or "Failed" (`format.ts:1-6`), plus "Finished {date time}" under Complete.
- Fix: show an info badge with a clock icon, "Backfilling history", next to the as-of time only while pending or backfilling. Show nothing when complete. Failed has no design state.
- Visual: confirmed for completed rows (app shows "Complete / Finished 28 nov 2026, 17:06" in its own column where the design shows nothing); the backfilling badge state is not visible

#### SY-28 Newly added row is not highlighted
- Category: missing state. Severity: low
- Design: variant `added`: `<tr class="ep-current">`, with `--target-source-subtle` background and a 3px inset `--primary` bar on the first cell.
- App: `SymbolsTable.tsx:85` `<tr className="border-b last:border-0">`, the same for all rows.
- Fix: highlight the just-added Symbol's row with the `ep-current` treatment.
- Visual: not visible (no app image of a just-added row)

#### SY-29 Extra "Remove" action in the table
- Category: extra element. Severity: medium
- Design: no actions column and no remove control in any Symbols artboard.
- App: `SymbolsTable.tsx:21-80` `RemoveControl` (an outline "Remove" button, then an inline "Remove {name}? Its stored prices are deleted too." with "Confirm remove" and "Cancel"), placed in the "Actions" column at line 116-118.
- Fix: remove per the design, or ask the owner where removal lives.
- Spec conflict: spec 03 line 61: "26. As the owner, I want to remove a Symbol I added by mistake, so that the list stays clean." D04 itself does not mention removal. Owner decides.
- Visual: confirmed (a "Remove" outline button on every row)

#### SY-30 Sortable "Symbol" header and name sort (needs backend)
- Category: missing element / needs backend. Severity: medium
- Design: `<th aria-sort="ascending" style="width: 34%"><button>Symbol <svg …chevron-up…/></button></th>` plus toolbar "Sorted by name".
- App: `SymbolsTable.tsx:181-185` plain `<th>`s, unsortable. Rows come in API order. `backend/src/app/marketdata/adapters/outbound/symbol_reader.py:35` orders by `SymbolRow.id` (insertion order). `GET /api/v1/symbols` in `openapi.json` takes only `cursor` and `limit`, with no sort parameter.
- Fix: order `GET /api/v1/symbols` by name (or add a `sort` parameter) in module `marketdata`. Render the sortable header with `aria-sort`.
- Visual: confirmed (no sort chevron on the first header; app rows are in insertion order World, Growth, Steady, not by name)

#### SY-31 Pager replaced by "Load more" (needs backend)
- Category: wrong structure / needs backend. Severity: medium
- Design: `<div class="ep-pager" style="border-top:1px solid var(--border)"><span class="num">1–3 of 3</span><div class="ep-row"><button class="ep-btn ep-btn-outline ep-btn-sm" disabled>[chevron-left]Previous</button><button … disabled>Next[chevron-right]</button></div></div>`. It is always shown, with buttons disabled on a single page.
- App: `SymbolsTable.tsx:194-204` centred outline "Load more" button, shown only when `hasNextPage`. With a single page (the usual case) nothing at all renders below the table: no range text and no buttons.
- Fix: render the pager. "x–y of N" needs a total, and "Previous" needs a backward cursor. Neither exists in `CursorPage_SymbolView_` (module `marketdata`). Without them only Next is possible.
- Visual: corrected — on a single page the app renders nothing at all below the table (no "Load more", no "1–3 of 3", no pager), where the design always shows the pager with disabled Previous/Next. "Load more" appears only with a next page and is not in any image

#### SY-32 Last price format
- Category: wrong style. Severity: low
- Design: `<td class="r">€&nbsp;38,92</td>` (2 decimals). The Symbol page builds its quote with `Intl.NumberFormat('nl-NL', {minimumFractionDigits:2, maximumFractionDigits:2})`.
- App: `SymbolsTable.tsx:98-100` and `SymbolPage.tsx:96` use `formatPrice` (`lib/format.ts:5-17`, `maximumFractionDigits: 4`), so a 4-dp price shows 4 decimals.
- Fix: show 2 decimals, or confirm 4 dp. ADR 0004 says prices are 4 dp at the boundary, so this conflicts with an ADR, not with D04. Owner decides.
- Visual: confirmed (desktop-symbols: "€ 53,659", 3 decimals, where the design always shows 2)

#### SY-33 Row height, padding and hover
- Category: wrong style. Severity: low
- Design: `.sy-tall td{height:56px}`, `.ep-table td{padding:0 12px; border-bottom:1px solid var(--border)}`, `tbody tr:hover td{background:var(--accent)}`, 13px text.
- App: `SymbolsTable.tsx:86-116` `py-3 pr-4` cells with content-driven height (about 61px in the screenshots, set by the two-line Backfill cell and the 36px Remove button), `text-sm` (14px), no hover background.
- Fix: use 56px rows, 12px horizontal padding, 13px text and the accent hover.
- Visual: corrected — app rows are not shorter but slightly taller (about 61px, because the two-line Backfill cell and the 36px Remove button set the height) with 14px text; the design rows are a fixed 56px with 13px text. Padding and hover findings stand (hover not visible)

#### SY-34 Empty, loading and error states of the list (no design state)
- Category: n/a (not covered by design)
- Design: every Symbols artboard has 3 or 4 added symbols. No empty, loading or error frame exists for the table.
- App: `SymbolsTable.tsx:150-158` (3 skeleton bars), `159-165` ("Could not load symbols."), `167-175` (Card "No symbols yet. Search above to add one.").
- Fix: none from the design. Keep these inside the table card once SY-23 is done.
- Visual: confirmed as app-only states (empty-symbols shows a bordered card "No symbols yet. Search above to add one."; state-loading-symbols shows three full-width faint bars, not a table frame); no design frame to compare

#### SY-35 Per-row stale indicator (no design state)
- Category: n/a (not covered by design)
- Design: no stale marker on Symbols list rows.
- App: `DataAgeBadge` in each row turns amber with "Stale" when `refreshed.stale` (`SymbolsTable.tsx:102-106`).
- Fix: owner to decide. Spec 03 story 18 wants data age "wherever prices show".
- Visual: not visible (no stale row in the app images)

---

## 2. Symbol screen (`Symbol.dc.html`)

### 2.1 Page header

#### SY-36 Missing breadcrumbs
- Category: missing element. Severity: medium
- Design: `<div class="ep-crumbs"><a href="#">Symbols</a><span>/</span><span>Symbol</span></div>` above the h1 (13px, muted).
- App: `SymbolPage.tsx:88-108` has no breadcrumb. There is no link back to `/symbols` on the page.
- Fix: add the "Symbols / Symbol" crumb with a link to `/symbols`.
- Visual: confirmed (desktop-symbol-fake-world-fund vs Symbol: no "Symbols / Symbol" crumb; the h1 is the first element)

#### SY-37 Header meta line structure and missing currency
- Category: wrong structure / missing element. Severity: high
- Design: one `.meta` row (13px, muted, 8px gap): `<span class="ep-mono">XS0000FAKE01</span> · <span>XETRA · EXSP</span> · <span>EUR</span> · <b class="num" style="color:var(--foreground); font-weight:600; font-size:16px">€ 98,31</b> <span>(delayed)</span> [age chip]`.
- App: `SymbolPage.tsx:90-107` puts `{isin} · {exchange} · {ticker}` in a `<p>` (no mono ISIN, no currency). The quote sits on a separate line as `text-3xl font-semibold` (30px) with `(delayed)` in `text-sm`, followed by the DataAgeBadge.
- Fix: one meta row with a mono ISIN, "exchange · ticker", the currency (`SymbolView.currency` exists), the quote in 16px weight 600, "(delayed)" and the age chip.
- Visual: confirmed (app: "ZZTEST000004 · XETR · FAKE.DE" in sans-serif, no currency; the quote on its own line at about 30px; design: one 13px row with a 16px quote)

#### SY-38 Data-age chip copy, icon and style
- Category: wrong copy / wrong style. Severity: medium
- Design: normal: `<span class="ep-age"><svg …clock…/>Prices as of 21 nov, 18:35</span>` (24px tall, `--muted` background, `--border`, 12px weight 500, 13px icon). Stale: `<span class="ep-age ep-age-stale"><svg …warning triangle…/>Stale: prices from 20 nov</span>` (status-warning subtle, text and border).
- App: `DataAgeBadge.tsx:39-52` has no icon, includes the year and appends the relative age: "Prices as of 21 nov 2026, 18:35 · 3 h old". Stale reads "Stale Prices as of … · x d old" in `amber-400/50/900`.
- Fix: add the clock or warning icon. Use the normal copy "Prices as of {d mmm, HH:mm}" and the stale copy "Stale: prices from {d mmm}". Use the `ep-age` and `ep-age-stale` tokens.
- Visual: confirmed for the normal chip (no clock icon, year included, "· just now" appended, white bordered pill instead of the muted ep-age chip); the stale chip is not visible

### 2.2 Status alerts

#### SY-39 Stale warning is not an alert component and its copy differs
- Category: wrong style / wrong copy. Severity: medium
- Design: variant `stale`: `<div class="ep-alert ep-alert-warning" role="status"><svg …triangle…/><div><p class="ep-alert-title">Market data unavailable</p>Showing prices from 20 nov. They update when the provider is back.</div></div>`.
- App: `SymbolPage.tsx:110-117` `<p role="alert" className="rounded-md border border-amber-400 bg-amber-50 p-3 text-sm text-amber-900">Market data unavailable — showing prices from {formatInstantDate(as_of)}</p>`. It has no icon and no title/body split, the date includes the year, and the role is `alert` where the design uses `status`.
- Fix: use a warning alert with an icon, title "Market data unavailable" and body "Showing prices from {d mmm}. They update when the provider is back."
- Spec conflict: D04 line 36: `stale data ("Market data unavailable — showing prices from 20 Nov") warning`. The app follows this one-line copy. The design splits it into a title and body.
- Visual: not visible (no app image of the stale state)

#### SY-40 Backfilling is a plain text line, not an info alert
- Category: wrong style / wrong copy. Severity: medium
- Design: variant `backfilling`: `<div class="ep-alert ep-alert-info" role="status"><svg …info…/><div><p class="ep-alert-title">Loading full price history…</p>Prices back to the fund's first trading day are loading in the background. The chart fills in when they are ready; you can leave this page.</div></div>`.
- App: `SymbolPage.tsx:119-123` `<p role="status" className="text-sm text-muted-foreground">Loading full price history…</p>`.
- Fix: use an info alert with an icon, the title and the body copy.
- Visual: not visible (no app image of the backfilling state)

#### SY-41 Backfill failed, refresh error and prices error (no design state)
- Category: n/a (not covered by design)
- App: `SymbolPage.tsx:124-138` renders plain `text-destructive` paragraphs.
- Fix: none from the design. Consider `ep-alert-error`.
- Visual: not visible (no error states in the images)

### 2.3 Price history card

#### SY-42 Chart is not in a card with heading and help text
- Category: missing element. Severity: high
- Design: `<section class="ep-card" style="padding:16px 20px 20px; display:flex; flex-direction:column; gap:16px" aria-label="Price history">`. Header row: `<h2 class="ep-h3">Price history</h2><p class="ep-help">Daily close since the first trading day, 4 may 2010. Scroll or drag the slider to zoom.</p>`, with the controls on the right.
- App: `PriceChart.tsx:94-152` `<section aria-label="Price history of {name}" className="flex flex-col gap-2">`, with no card, heading or help text.
- Fix: wrap the chart in a card with heading "Price history" and the help line. Take the date from `SymbolView.first_trading_date`, which the API already sends once backfill completes.
- Visual: confirmed (the app chart sits directly on the page background, no card, no "Price history" heading or help line)

#### SY-43 Range presets incomplete and wrong control type
- Category: missing element / wrong style. Severity: high
- Design: `<div class="ep-seg" role="group" aria-label="Range">` with buttons `1M`, `6M`, `1Y`, `5Y`, `10Y`, `Max` (Max `aria-pressed="true"`). The segmented control has a muted track, 28px buttons, and a pressed state of white background, shadow and outline.
- App: `PriceChart.tsx:21-25` `PRESETS` holds only `1Y`, `5Y`, `Max`. Lines 96-107 render separate `<Button>`s, filled `default` (primary) when pressed and `outline` otherwise, at 36px.
- Fix: add 1M, 6M and 10Y. Render as a segmented control (`ep-seg`) in the card header.
- Visual: confirmed (three separate 36px buttons 1Y | 5Y | Max, Max filled dark blue; design has six segments in a muted track with a white pressed segment). Placement differs too: see SY-53V

#### SY-44 Chart/Table view toggle is a single secondary button
- Category: wrong structure / wrong copy. Severity: medium
- Design: `<div class="ep-seg" role="group" aria-label="View">` with two buttons: `[line-chart icon] Chart` (pressed) and `[grid icon] Table`, beside the range control in the card header.
- App: `PriceChart.tsx:108-115` `<Button variant="secondary" aria-pressed={table} className="ml-auto">Table view</Button>`.
- Fix: replace it with a two-option segmented control "Chart | Table" with icons.
- Visual: confirmed (a single filled light-grey "Table view" button, no icons, no Chart segment)

#### SY-45 Chart styling does not use the design's chart tokens or annotations
- Category: wrong style / missing element. Severity: high
- Design (1096×504 total): grid lines `--chart-grid` (#e7ebef), axis `--chart-axis` (#8b96a3) with 5px year ticks, price line `--chart-price` (#17212b) 1.5px. An end-point dot (r=4, `--chart-price` fill, `--card` 2px stroke) carries a bold 12px end label "€ 98,31" to its right. Y-axis labels read "€ 0 … € 100" in steps of 20, 11px, muted, tabular. X-axis labels show years (2011…2026). The zoom slider is a 36px band (`--muted` fill, `--chart-zoom` stroke) with a mini area in `--chart-zoom-fill` at 0.7 opacity, a mini line in `--primary` and 8×24 rounded handles. The date labels "4 may 2010" (left) and "21 nov 2026" (right) sit under the slider.
- App: `PriceChart.tsx:46-71` uses the ECharts default theme (`useEchart.ts:14` `init(host, undefined, …)`), so the line takes the default palette colour. It has no end marker or label, no € in axis labels (default value formatter), an x-axis of raw ISO date categories, the default slider styling (`height: 24`, blue tint, centre grip) and no start or end date labels. The rendered line is the ECharts default blue. The whole chart host is `h-96` (384px, `PriceChart.tsx:121`) including the slider, where the design's block is 504px (388px plot plus axis, slider and date labels).
- Fix: theme the ECharts options from the chart tokens. Add the end dot and label, the € y-labels, year x-labels, the styled slider and the start and end date labels. Use a 504px height.
- Visual: corrected — confirmed as written, plus details the images add. The line is the ECharts default blue (#5470c6), not near-black; the y-axis is auto-scaled (40–160, 25–60, 50–100) instead of starting at € 0 (split out as SY-52V); x labels are ISO dates "2024-01-01" at irregular intervals; the slider is the default blue-tinted band with a centre grip and no date labels; the plot is about 384px high against the design's 388px plot plus slider and labels (the 504px is the whole chart block, so the height gap is smaller than stated)

#### SY-46 Backfilling chart placeholder missing
- Category: missing state. Severity: high
- Design: variant `backfilling` keeps the chart card and its header, with all range and view buttons `disabled`. The body has skeleton y-labels, a 1040×388 skeleton plot and a skeleton slider. Centred over it sits a card-styled box: `[clock icon] <b>Loading full price history…</b><div class="ep-small ep-muted">Daily closes from 4 may 2010 to today</div>`.
- App: `SymbolPage.tsx:139-144` renders no chart area at all while backfilling (prices are only fetched when `complete`, line 63-67). The skeleton is only `Skeleton className="h-96"` (`SymbolPage.tsx:20-26`) for the complete-but-loading case.
- Fix: render the chart card with disabled controls, the skeleton layout and the centred loading box during pending and backfilling.
- Needs backend: "Daily closes from {first trading day}" needs the first trading date while backfilling. `first_trading_date` is set only in `Symbol.complete_backfill` (`backend/src/app/marketdata/domain/symbol.py:62-66`), so it is null until backfill completes (module `marketdata`). Otherwise drop the date from the copy.
- Visual: not visible (no app image of the backfilling state)

#### SY-47 Table view styling
- Category: wrong style. Severity: low
- Design: no artboard shows the Table view itself. Only the toggle exists.
- App: `PriceChart.tsx:124-151` simple table plus "Show more".
- Fix: none determinable. Use `ep-table` styling for consistency.
- Visual: not visible (no Table view in either image set)

### 2.4 Valuation area (placement only; contents are audited elsewhere)

#### SY-48 Valuation placement and when it shows
- Category: wrong structure (placement). Severity: low
- Design: directly below the Price history card, `<section aria-label="Reserved for valuation (added in D08)" style="min-height:360px; border:1px dashed var(--input); …">`. It shows in all three variants (`showReserved` defaults to true in normal, backfilling and stale). The `canvas.json` note `s1` says the chart card keeps its width and header so D08 can add controls beside the range presets.
- App: `SymbolPage.tsx:146` `{complete && <ValuationSection symbolId={symbolId} stale={stale} />}` sits below the chart, which matches. It is hidden while backfilling, where the design keeps the area.
- Fix: for the valuation auditor, decide what shows in that area while backfilling.
- Visual: confirmed for the complete state (valuation follows the chart, as in the design); the backfilling behaviour is not visible

### 2.5 Loading state of the page

#### SY-49 Page loading skeleton (no design state) and skeleton contrast
- Category: wrong style/token (the page-loading frame itself is not covered by design). Severity: low
- Design: the skeleton bars the design does show (SymbolsSearching rows, SymbolBackfilling plot and slider) use `--skeleton` #e6eaef and read clearly against white and the page background.
- App: `SymbolPage.tsx:28-37` HeaderSkeleton, and `79`.
- Fix: none from the design. Use the `--skeleton` token (`.ep-skel`) instead of `bg-muted` (`components/ui/skeleton.tsx:6`).
- Visual: corrected — severity raised from n/a to low. state-loading-symbol and state-loading-symbols show skeleton blocks barely distinguishable from the page background (`bg-muted` oklch(0.965) on `--background` oklch(0.985)), where the design's `--skeleton` #e6eaef bars (SymbolsSearching, SymbolBackfilling) are clearly visible. The app header skeleton is also shaped differently (no crumb, no meta row)

---

## 3. Shared components used by this slice

#### SY-50 Button sizes
- Category: wrong style/token. Severity: low
- Design: `.ep-btn-sm` is height `--control-height-sm` (32px), padding 0 12px, 13px. `.ep-btn-outline` has border `--input` (#8b96a3) and `--shadow-xs`. All table and search actions use `ep-btn-sm`.
- App: `components/ui/button.tsx:13-18` has only `default` (`h-9`) and `lg` sizes, no `sm`. The outline variant is `border bg-card` with the light `--border`, no shadow and `hover:bg-muted` (the design uses `--accent`).
- Fix: add an `sm` size (32px, 13px) and align the outline variant with the design's border, shadow and hover.
- Visual: confirmed (all app buttons are 36px high with 14px text and a pale border; the design's table and search buttons are 32px with a darker border)

#### SY-51 Badge variants missing
- Category: missing element. Severity: medium
- Design: `ep-badge-outline`, `-info`, `-success`, `-error`, `-warning` (22px tall, 4px radius, 12px weight 500, 12px icon, status subtle background, text and border).
- App: `components/ui/badge.tsx:10-15` has `default`, `secondary`, `destructive` (solid destructive with white text) and `outline`. It has no info, success, warning or subtle error variants.
- Fix: add info, success, warning and error badge variants from the status tokens.
- Visual: confirmed (no badge of any status variant appears in the app images; currency and "Added" are plain text or buttons)

---

## 4. Findings from the visual check

#### SY-52V Price chart y-axis does not start at € 0 and has no € labels
- Category: wrong style. Severity: medium
- Images: symbols--Symbol.png and symbols--SymbolStale.png vs desktop-symbol-fake-world-fund.png, -growth-fund.png, -steady-fund.png.
- Design: the y-axis always starts at "€ 0" and runs in round steps ("€ 0 … € 100" by 20), so the line shows growth in proportion.
- App: `PriceChart.tsx:55` `yAxis: { type: "value", scale: true }` auto-scales to the data range (40–160, 25–60, 50–100 in the screenshots), which exaggerates moves; the labels are bare numbers without €.
- Fix: drop `scale: true` (or set `min: 0`) and add an axis label formatter "€ {n}". (The € part is also listed in SY-45.)
- Visual: confirmed

#### SY-53V Chart controls sit above the chart on the left, not in the card header on the right
- Category: wrong layout. Severity: medium
- Images: symbols--Symbol.png vs desktop-symbol-fake-world-fund.png.
- Design: one header row inside the card: title "Price history" and help line on the left; the Range segmented control and, after an 8px gap, the View (Chart | Table) segmented control grouped together on the right.
- App: `PriceChart.tsx:95-116` puts the range buttons at the far left of a toolbar row and pushes "Table view" to the far right with `ml-auto`, so the two controls are split across the full width and nothing sits on the left as a title.
- Fix: with SY-42, build the card header as title/help left and both segmented controls grouped right.
- Visual: confirmed

#### SY-54V Native search clear button appears in the input
- Category: extra element. Severity: low
- Images: symbols--Main.png / symbols--SymbolsNoResults.png vs desktop-symbols-search-results.png / state-symbols-no-results.png.
- Design: the search input with a value shows only the leading icon and the text; no clear control (clearing is the "Clear search" button in the no-results block, SY-13).
- App: a blue "×" at the right end of the input once text is typed. It is the browser's native `type="search"` cancel button (`SymbolSearch.tsx:93`); `components/ui/input.tsx:10` does not reset `::-webkit-search-cancel-button`.
- Fix: hide the native cancel button (`[&::-webkit-search-cancel-button]:appearance-none`) or keep it deliberately and style it with `--muted-foreground`; owner decides.
- Visual: confirmed

#### SY-55V Content column narrower and offset: sidebar width, gutters and max width
- Category: wrong layout. Severity: medium
- Images: every Symbols and Symbol pair (for example symbols--SymbolsEmpty.png vs desktop-symbols.png).
- Design: sidebar 240px; content runs from x=272 to x=1408 at 1440px (32px gutters, no max width), so cards are 1136px wide.
- App: `AppShell.tsx:17` `w-64` (256px sidebar) and `AppShell.tsx:50` `mx-auto w-full max-w-6xl p-8` put the content at x=304 to x=1392 (1088px), with extra space on both sides.
- Fix: 240px sidebar, 32px main padding, no `max-w-6xl` (or match the design's width rule). Shared with the shell audit (01).
- Visual: confirmed

#### SY-56V Sidebar look differs (icons, logo mark, background, footer)
- Category: wrong style / missing element. Severity: medium
- Images: every pair (for example symbols--SymbolsEmpty.png vs desktop-symbols.png).
- Design: muted grey sidebar (same tone as the page) with a dark square logo mark before the product name, a 16px line icon before every nav item, items in foreground colour at weight 500, a numeric unread badge on Notifications, and a footer of two icon nav links ("Search symbols", "Log out"; see SY-01).
- App: `AppShell.tsx:17` white `bg-card` sidebar with a right border; `AppShell.tsx:19-21` text-only product name in primary colour; `AppShell.tsx:26-34` items without icons in `text-muted-foreground`; `AppShell.tsx:41-48` footer shows the session e-mail and a full-width outline "Log out" button. (The unread badge cannot be judged: no unread notifications in the app data.)
- Fix: belongs to the shell audit (01-shell-dashboard); listed here because it frames every screen in this slice.
- Visual: confirmed

#### SY-57V Added-symbols header cells not aligned with right-aligned values
- Category: wrong alignment. Severity: low
- Images: symbols--SymbolsEmpty.png vs desktop-symbols.png.
- Design: "Last price" and "As of" headers are right-aligned over right-aligned values (`th.r`, `td.r`).
- App: `SymbolsTable.tsx:181-185` renders every `<th>` left-aligned (`text-left` on the table), while the price cell is `text-right` (`SymbolsTable.tsx:98`), so "Last price" sits left of its column while the values hug the right edge; the "Data age" header and pills are left-aligned.
- Fix: right-align the Last price and As of headers and cells.
- Visual: confirmed

#### SY-58V Exchange and ticker shown as raw provider codes (owner check)
- Category: wrong copy / format (possibly data). Severity: low
- Images: symbols--Main.png and symbols--SymbolsEmpty.png vs desktop-symbols-search-results.png and desktop-symbols.png; symbols--Symbol.png vs desktop-symbol-fake-world-fund.png.
- Design: exchange as a display name ("XETRA", "Euronext Amsterdam", "London Stock Exchange", "SIX Swiss Exchange") and a bare ticker ("EXSP").
- App: exchange "XETR" (a MIC code) and ticker "FAKE.DE" (provider suffix), rendered unchanged from `SymbolView.exchange`/`ticker` and `ListingView.exchange`/`ticker` (`SymbolsTable.tsx:96-97`, `SymbolSearch.tsx:32`, `SymbolPage.tsx:91`). The API has one `exchange` string and no display name. This may be only the fake provider's data; with the real provider the strings may differ.
- Fix: owner to confirm what the real provider returns. If it returns codes, a display name needs a mapping (module `marketdata`, needs backend or a presentation table).
- Visual: confirmed (as a difference in the images; cause not certain)

---

## Needs backend (summary)

| ID | What | Missing in API | Module |
| --- | --- | --- | --- |
| SY-05 | "N symbols" count | `total` on `GET /api/v1/symbols` page | marketdata |
| SY-06 | List-level "Prices as of" | list-level `prices_as_of` (or confirm client max) | marketdata |
| SY-30 | Sorted by name, sortable header | name ordering or `sort` param on `GET /api/v1/symbols` (now ordered by id) | marketdata |
| SY-31 | Pager "1–3 of 3", Previous | `total` and a backward cursor on the page | marketdata |
| SY-46 | "Daily closes from {first day}" while backfilling | `first_trading_date` is null until backfill completes | marketdata |

Everything else the design shows is already in the API: listing `currency`, `can_add`, `reason`, `symbol_id`; `SymbolView.currency`, `first_trading_date` (after backfill), `backfill_state`, `latest_price.as_of`, `price`; `QuoteRefreshView.stale`.

## Spec conflicts (owner decides)

- SY-24: D04 line 17 "last price and data age" versus the design's "As of" column. The D04 prompt (line 34) says `"as of" date`, which agrees with the design.
- SY-29: spec 03 story 26 (remove a Symbol) versus the design, which has no remove control.
- SY-39: D04 line 36 one-line copy "Market data unavailable — showing prices from 20 Nov" versus the design's title and body alert.
- SY-32: ADR 0004 (prices 4 dp) versus the design's 2-dp prices. This is an ADR conflict, not D04.

## Could not verify

- Hover, focus and interactive behaviour (the design is static): row hover, sort toggling, toast auto-dismiss, what "Clear search" does beyond clearing.
- The Table view on the Symbol page (only its toggle is designed).
- Error states (search provider down, add 409 or failure, list load failure, backfill failed, quote refresh failure), the empty added-symbols list and loading skeletons: none is designed.
- Whether the "Search symbols" nav item should be active on the Symbol page (`Symbol.dc.html` does not mark it current).
- Dark theme and phone width: not defined by the design.
- The rendered look in a browser: the source audit compared markup and code only; the "Visual check" section above adds a comparison of rendered images. Design states with no app image (searching, just-added toast and highlighted row, non-EUR rows, backfilling, stale) remain source-only.
