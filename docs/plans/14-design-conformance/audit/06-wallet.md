# Design-conformance audit: Wallet (D05)

## Visual check

Rendered images compared (design artboard vs app screenshot at 1440px):
- wallet--Main.png vs desktop-wallet.png
- wallet--Loading.png vs state-loading-wallet.png
- wallet--Empty.png vs empty-wallet.png
- wallet--NoMatch.png vs state-wallet-filter-no-match.png
- wallet--AddBuy.png vs state-wallet-add-buy.png and desktop-wallet-add-transaction.png (sheet just opened)
- wallet--AddDividend.png vs state-wallet-add-dividend.png
- wallet--FormErrors.png vs state-wallet-form-errors.png
- wallet--Oversell.png vs state-wallet-oversell-before-save.png and state-wallet-oversell-after-save.png
- wallet--DeleteConfirm.png vs state-wallet-delete-confirm.png
- phone-wallet.png was not compared: the design defines no phone width.

Results for the 60 existing entries: **47 confirmed** (WA-08 counted as confirmed for its position), **8 not visible** (WA-17, 20, 21, 33, 37, 42, 43, 60), **5 corrected** (WA-11, 29, 30, 40, 53), **0 removed**. **5 new findings** (WA-61V to WA-65V).

All nine design states have an app image, so no state is source-only. Within the states, these remain source-only because the app data or screenshots do not exercise them: null values / dashes (WA-17), incomplete prices (WA-20), dividend and fee rows in Transactions (WA-33), more than one page of transactions (WA-37), error and stale states (WA-42, WA-43; neither side has an image), and edit mode, Fee form and delete refusal (no design artboard).

Notes:
- In wallet--Main.png the holdings symbol *name* renders in a monospace face. `bundle.css` `.ep-sym b` sets only weight and colour, so this is read as a render quirk, not a design intent (see WA-15).
- desktop-wallet-add-transaction.png is a full-page capture: the overlay and sheet cover only the top 900px because they are `position: fixed`. That is a capture artefact, not a finding.
- The Performance section's internals (its own "Prices as of" badge, chart, loading text) were left to the other checker.

Severity counts after this pass: high 21, medium 22, low 21, plus one note with no severity (WA-08). Total 65 entries.

Design: https://claude.ai/artifact/AMzexqW5c5urDX2PK4g5Bh, version 1795880320-8f9e. All nine artboards (`AddBuy`, `AddDividend`, `DeleteConfirm`, `Empty`, `FormErrors`, `Loading`, `NoMatch`, `Oversell`) are thin wrappers: `<dc-import name="Main" mode="...">`. So every state is defined in `project/Main.dc.html`, selected by `mode` (`filled`, `loading`, `nomatch`, `buy`, `dividend`, `oversell`, `errors`, `delete`, `empty`). Classes are resolved from `project/ds/etf-planner/components/bundle.css` and tokens from `project/ds/etf-planner/tokens.css`. The tokens file says "light theme only", and the design prompt says "desktop-only". So the design defines **no dark theme and no phone width**, and none are reported.

Code paths are relative to `frontend/src/` unless they start with `docs/` or `backend/`.

Severity counts before the visual check: high 21, medium 20, low 18, plus one note with no severity (WA-08). Total 60 entries. (Updated counts are in "Visual check" above.)

---

## 1. Wallet screen > Page header

### WA-01: Header meta line replaced by a static description
- Category: wrong copy. Severity: medium.
- Design: Main.dc.html l.49-53, `.meta`: with data, `<span>4 symbols</span><span>·</span><span>63 transactions</span>`. When empty, `Nothing recorded yet`. While loading, a 200×14 skeleton.
- App: `features/wallet/WalletPage.tsx:100` `description="What you hold, what it cost and what it is worth."` always.
- Fix: render `{n} symbols · {m} transactions` (data), `Nothing recorded yet` (empty) or a skeleton (loading) instead of the description.
- Needs backend: the symbol count can come from `holdings.rows.length`. The transaction count has no source: `CursorPage_TransactionListItem_` has only `items` and `next_cursor`. Missing: a `total` field, or a count endpoint, on `GET /api/v1/transactions` (module `portfolio`). See WA-60.
- Visual: confirmed (Main vs desktop-wallet; Empty vs empty-wallet; Loading vs state-loading-wallet: the app always shows the static description).

### WA-02: "Import CSV" header button is missing
- Category: missing element. Severity: high.
- Design: Main.dc.html l.58, `<button class="ep-btn ep-btn-outline"><svg …upload…/>Import CSV</button>` between "Box 3 estimate" and "Add transaction".
- App: `WalletPage.tsx:101-111` has no Import action.
- Fix: add an outline button with the upload icon that links to `/import`.
- Visual: confirmed (Main vs desktop-wallet).

### WA-03: "Box 3 estimate" is a text link, not a ghost button with an icon
- Category: wrong style/token. Severity: medium.
- Design: Main.dc.html l.57, `ep-btn ep-btn-ghost` (36px high, 500 weight, foreground colour) with a file-text icon.
- App: `WalletPage.tsx:103-105`, `<Link className="text-sm text-primary underline-offset-4 hover:underline">`.
- Fix: render it as a ghost button (Button `asChild` + Link) with the file icon.
- Visual: confirmed (Main vs desktop-wallet: primary-blue text link, no icon).

### WA-04: Extra "Manage symbols" link in the header
- Category: extra element. Severity: medium.
- Design: Main.dc.html l.56-60 has exactly three actions: Box 3 estimate, Import CSV, Add transaction.
- App: `WalletPage.tsx:106-108`, `<Link to="/symbols">Manage symbols</Link>`.
- Fix: remove it from the Wallet header (or ask the owner where Symbol management belongs).
- Visual: confirmed (Main vs desktop-wallet).

### WA-05: "Add transaction" button has no plus icon
- Category: missing element. Severity: low.
- Design: Main.dc.html l.59, `ep-btn ep-btn-default` with `<path d="M12 5v14M5 12h14"/>` before the label.
- App: `WalletPage.tsx:109`, `<Button>Add transaction</Button>` with text only.
- Fix: add the plus icon.
- Visual: confirmed (Main vs desktop-wallet).

### WA-06: Header actions shown in the empty and loading states
- Category: wrong structure. Severity: medium.
- Design: Main.dc.html l.55 shows the actions only under `hasData`. While loading (l.62-64) they are three button-sized skeletons (130/110/140×36). When empty there are no header actions; the empty card carries them.
- App: `WalletPage.tsx:101-111` always renders the actions.
- Fix: hide the actions when the wallet is empty, and show skeletons while holdings load.
- Visual: confirmed (Empty vs empty-wallet and Loading vs state-loading-wallet: the full action set renders in both).

### WA-07: PageHeader alignment and spacing differ from `.ep-pagehead`
- Category: wrong style/token. Severity: low.
- Design: bundle.css `.ep-pagehead{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;min-height:64px}`. `.meta` uses `margin-top:4px; font-size:13px; gap:8px`. Sections sit in `.ep-content` with `gap:24px`.
- App: `features/shell/PageHeader.tsx:14`, `items-start … pb-6`. The description is `text-sm` (14px) (l.17). The Wallet sections use `mb-8` (`PerformanceSection.tsx:79`) and `mt-8` (`TransactionsSection.tsx:68`), which is 32px.
- Fix: `items-end min-h-16`, a 13px meta line, and a uniform 24px gap between page sections. PageHeader is shared, so check the other screens' designs too.
- Visual: confirmed (Main vs desktop-wallet: the app's actions sit level with the title, the design's sit on the meta line's baseline; section gaps are visibly larger than the design's 24px).

## 2. Wallet screen > Performance slot (position only)

### WA-08: Performance section position (not audited internally)
- Category: none (note only).
- Design: Main.dc.html l.103-109. A reserved slot is the first section under the header, above Holdings, full width.
- App: `WalletPage.tsx:113-117`. `PerformanceSection` is rendered first under the header, above Holdings. The position matches. Its internals belong to another audit. Note: in the empty state it renders its own "No transactions yet" card (`PerformanceSection.tsx:108-121`), but the design shows no performance section when the wallet is empty (l.100, `hasData` only). See WA-44.
- Visual: confirmed (position only; Main vs desktop-wallet).

## 3. Wallet screen > Holdings box

### WA-09: Holdings has no table container or toolbar
- Category: wrong structure. Severity: high.
- Design: Main.dc.html l.112-116, `<section class="ep-table-wrap">` (1px border, `radius-lg` 8px, card background, overflow hidden). Inside it is `<div class="ep-toolbar" style="height:52px">` holding the `h2` "Holdings" (`margin-right:auto`) and the price-age badge, with a bottom border.
- App: `WalletPage.tsx:28-39`. The heading and badge sit in a `mb-3 flex` div outside any box, and the table (`HoldingsTable.tsx:67`) is a bare `<table>` on the page background.
- Fix: wrap the heading, badge and table in a bordered card with a 52px toolbar row.
- Visual: confirmed (Main vs desktop-wallet).

### WA-10: Table header cells unstyled (no muted band, wrong height)
- Category: wrong style/token. Severity: high.
- Design: bundle.css `.ep-table th{font-size:12px;font-weight:500;color:var(--muted-foreground);background:var(--muted);height:36px;border-bottom:1px solid var(--border)}`. With `.ep-dense`, padding is `0 10px`.
- App: `HoldingsTable.tsx:70-75`, `border-b text-xs text-muted-foreground` with `pb-2 pr-4`. No muted background and no fixed height.
- Fix: give header cells the muted background, 36px height and 10px side padding.
- Visual: confirmed (Main vs desktop-wallet: no muted header band).

### WA-11: Row height, font size and hover differ
- Category: wrong style/token. Severity: medium.
- Design: `table.ep-table{font-size:13px;line-height:18px}`, `.ep-table td{height:var(--table-row-height)=40px;padding:0 10px (dense)}` and `tbody tr:hover td{background:var(--accent)}`.
- App: `HoldingsTable.tsx:30,34,67`, `text-sm` (14px) and `py-3 pr-4`. With the two-line symbol cell (14px name + 12px ISIN) rows render about 61px tall (desktop-wallet.png). No hover background.
- Fix: 13px text, 40px rows, 10px side padding and an accent hover.
- Visual: corrected: app rows are about 61px, not about 44px (desktop-wallet): the two-line symbol cell at 14px + 12px plus `py-3` makes them half as tall again as the design's 40px rows, which hold the same two lines (Main).

### WA-12: Symbol, Value and Unrealized € columns are not sortable
- Category: missing element. Severity: medium.
- Design: Main.dc.html l.120-125. Symbol has `aria-sort="none"` with a `<button>` and an up/down icon. Value has `aria-sort="descending"` (default sort, chevron-down, header in foreground colour via `.ep-table th[aria-sort=descending]{color:var(--foreground)}`). Unrealized € has `aria-sort="none"` with a button.
- App: `HoldingsTable.tsx:71-79`. The headers are plain text and rows keep the API order.
- Fix: add client-side sort buttons on those three columns, default Value descending. The holdings list is not paginated, so no backend is needed.
- Visual: confirmed (Main vs desktop-wallet: no sort icons, Value header not emphasised).

### WA-13: Gain/loss values are not coloured
- Category: wrong style/token. Severity: high.
- Design: Main.dc.html l.139-141. `td class="r {{h.uc}}"` on Unrealized € and Unrealized %, and `{{h.rc}}` on Realized, where `uc`/`rc` is `gain` or `loss` (`.gain{color:var(--gain)}`, `.loss{color:var(--loss)}`). Totals row l.151-153: `class="r gain"` on Unrealized €, Unrealized % and Realized.
- App: `HoldingsTable.tsx:49-51,96-98` uses the plain `num` class, with no colour.
- Fix: add `text-gain` / `text-loss` by sign on those three cells, in both the rows and the totals.
- Visual: confirmed (Main vs desktop-wallet: all gain/loss figures in foreground colour).

### WA-14: Signed money format puts the sign after the euro sign
- Category: wrong copy. Severity: medium.
- Design: Main.dc.html l.296-298 and l.151, `'+€ 15.481,60'`, `'−€ 431,60'`, `+€ 20.227,20` (sign before €, U+2212 minus).
- App: `HoldingsTable.tsx:14` uses `formatSignedMoney`. `lib/format.ts:57-58` (nl-NL, `signDisplay:"exceptZero"`) gives "€ +900,00" (its own doc comment) and "€ −431,60".
- Fix: format signed money as `{sign}€ {abs}`. The same applies to `formatMoney` for negatives where they appear.
- Visual: confirmed (desktop-wallet shows `€ +731,80`, `€ +90.731,80`; Main shows `+€ 15.481,60`).

### WA-15: Symbol link colour and ISIN font differ
- Category: wrong style/token. Severity: medium.
- Design: Main.dc.html l.134, `<div class="ep-sym"><a href="#"><b>{{h.name}}</b></a><span>{{h.isin}}</span></div>`. bundle.css: `.ep-table a{color:var(--foreground);text-decoration:none}` (underline on hover), `.ep-sym b{font-weight:500}`, `.ep-sym span{font-family:var(--font-mono);font-size:11px;line-height:14px;color:var(--muted-foreground)}`.
- App: `HoldingsTable.tsx:36-43`. The link is `font-medium text-primary` (primary blue). The ISIN is `text-xs text-muted-foreground` (12px, sans).
- Fix: foreground-coloured link with underline on hover, and the ISIN in mono at 11/14.
- Visual: confirmed (desktop-wallet: primary-blue name, sans ISIN). Note: in wallet--Main.png the name itself also renders in a monospace face; the CSS (`.ep-sym b`) sets only weight and colour, so this is treated as a render quirk and the finding keeps the sans name.

### WA-16: Totals row lacks the muted band and the heavy top border
- Category: wrong style/token. Severity: medium.
- Design: bundle.css `.ep-table tfoot td{background:var(--muted);font-weight:600;border-bottom:none;border-top:2px solid var(--input)}`. Main.dc.html l.147-156.
- App: `HoldingsTable.tsx:88`, `<tr className="font-semibold">` with no background and no border.
- Fix: muted background and a 2px `--input` top border on the totals cells.
- Visual: confirmed (Main vs desktop-wallet: plain totals row, no band or heavy rule).

### WA-17: Empty value shown as en dash instead of em dash
- Category: wrong copy. Severity: low.
- Design: Main.dc.html l.296,299, `div: '—'` (U+2014). Transactions use `'—'` too (l.311-319).
- App: `HoldingsTable.tsx:11` and `TransactionsTable.tsx:7`, `const DASH = "–"` (U+2013).
- Fix: use "—".
- Visual: not visible (no null values in the app shots, so no dash is shown).

### WA-18: Zero dividends shown as "€ 0,00" instead of "—"
- Category: wrong copy. Severity: low.
- Design: Main.dc.html l.296,299. Holdings with no dividends show `div: '—'`.
- App: `HoldingsTable.tsx:52`, `money(row.dividends)`. `HoldingResponse.dividends` is a non-null string, so zero renders "€ 0,00".
- Fix: show "—" when dividends is zero. Unverified: whether the design means zero or "never received"; zero is assumed.
- Visual: confirmed (desktop-wallet Dividends column `€ 0,00`; Main `—`).

### WA-19: Price-age badge format and style differ
- Category: wrong style/token. Severity: medium.
- Design: Main.dc.html l.115, `<span class="ep-age" title="Latest quote stored"><svg clock/>Prices as of 21 nov, 18:35</span>`. bundle.css `.ep-age{height:24px;gap:6px;border-radius:4px;font-size:12px;font-weight:500;color:var(--muted-foreground);background:var(--muted);border:1px solid var(--border)}`. Stale variant: `.ep-age-stale` (warning-subtle background, warning text and warning border).
- App: `components/DataAgeBadge.tsx:23-24,39-52`. No clock icon and no muted background (transparent). The text is `Prices as of {formatDateTime}` = "21 nov 2026, 18:35" (with the year, `lib/format.ts:115-125`), followed by `· {n} h old`. Stale uses `border-amber-400 bg-amber-50 text-amber-900` plus a "Stale" word. There is no `title`.
- Fix: clock icon, muted background, "Prices as of d mmm, HH:mm" without the age suffix, `title="Latest quote stored"`, and stale colours from the `status-warning` tokens. DataAgeBadge is shared, so check the other screens.
- Visual: confirmed (desktop-wallet: `Prices as of 28 nov 2026, 17:06 · just now` / `· 1 min old`, no clock icon, transparent background; Main: clock icon, muted chip, `21 nov, 18:35`).

### WA-20: Extra "incomplete prices" sentence with hard-coded amber
- Category: extra element. Severity: low.
- Design: Main.dc.html has no notice between the Holdings toolbar and the table.
- App: `WalletPage.tsx:50-55`, `<p className="mb-3 text-sm text-amber-900">A Symbol you hold has no price yet…</p>`.
- Fix: owner decision. If kept, use a design-system alert or warning style (`status-warning-*` tokens), not `amber-900`.
- Visual: not visible (no incomplete-price holdings in the app shots).

### WA-21: Holdings caption copy
- Category: wrong copy. Severity: low.
- Design: Main.dc.html l.118, `<caption>Holdings per symbol, in euro</caption>`.
- App: `HoldingsTable.tsx:68`, `Holdings per Symbol`.
- Fix: "Holdings per symbol, in euro".
- Visual: not visible (caption is not rendered visibly).

## 4. Wallet screen > Transactions box

### WA-22: Transactions has no table container or title toolbar
- Category: wrong structure. Severity: high.
- Design: Main.dc.html l.161-165, `<section class="ep-table-wrap">` with a 52px `ep-toolbar`: `h2` "Transactions" plus a right-aligned `<span class="ep-small ep-muted num">{{txCount}}</span>` ("63 transactions"). The filters (l.166), the table and the pager all sit inside the same bordered box.
- App: `TransactionsSection.tsx:68-71`. A bare `h2` with `mb-3`; filters, table and pager are loose on the page.
- Fix: one bordered card holding the title row, a filter toolbar, the table and the pager.
- Visual: confirmed (Main vs desktop-wallet).

### WA-23: Transaction count in the title row is missing
- Category: needs backend. Severity: medium.
- Design: Main.dc.html l.164 and l.342, `txCount`: `'63 transactions'`, or `'0 of 63'` when filtered with no matches.
- App: `TransactionsSection.tsx:69-71` shows no count.
- Fix: show the total, or "matches of total" when filters are active.
- Needs backend: `GET /api/v1/transactions` returns no total. Add `total` (filtered) plus an unfiltered total, or a count endpoint, in module `portfolio`.
- Visual: confirmed (Main and NoMatch vs desktop-wallet and state-wallet-filter-no-match).

### WA-24: Filter controls have visible labels and "All" options instead of placeholder values
- Category: wrong structure. Severity: high.
- Design: Main.dc.html l.166-171. One `ep-toolbar` (card background) holds: a symbol select (260px, `aria-label="Filter by symbol"`, default text `All symbols` in muted colour), a type select (140px, `All types`), a source select (170px, `All sources`), and a date-range button (230px, calendar icon, `All dates`, or `1 sep 2026 – 21 nov 2026` when set). There are no visible labels.
- App: `TransactionFilters.tsx:10-17,27`. Each control is wrapped in a visible `<label>` ("Symbol", "Type", "Source"), and the empty option reads `All` for every select. The layout is `mb-3 flex flex-wrap items-end gap-3` outside a toolbar.
- Fix: drop the visible labels in favour of `aria-label`, use "All symbols", "All types" and "All sources" as the empty options, apply the design widths, and put the filters in the toolbar band.
- Visual: confirmed (Main vs desktop-wallet). See also WA-62V (widths and chevrons).

### WA-25: Two native date inputs instead of one date-range control
- Category: wrong structure. Severity: medium.
- Design: Main.dc.html l.170, a single `button.ep-select.num` "Filter by date range" with a calendar icon showing `All dates` or `d mmm yyyy – d mmm yyyy`.
- App: `TransactionFilters.tsx:77-90`, two `<Input type="date">` labelled "From" and "To".
- Fix: one date-range picker control that writes `from`/`to`. The API already supports both.
- Visual: confirmed (Main vs desktop-wallet: two `dd/mm/yyyy` inputs).

### WA-26: "Clear filters" is an outline button instead of a link button
- Category: wrong style/token. Severity: low.
- Design: Main.dc.html l.19,171, `button.ep-link-btn` (primary colour, underlined, 13px) shown only when filters are active.
- App: `TransactionFilters.tsx:91-95`, `<Button variant="outline">Clear filters</Button>`. Shown only when filtered, which is correct.
- Fix: render it as a link-style button.
- Visual: confirmed (NoMatch vs state-wallet-filter-no-match: bordered button, not an underlined link).

### WA-27: Transactions table header unstyled; Actions header visible
- Category: wrong style/token. Severity: medium.
- Design: Main.dc.html l.177-187, the same `.ep-table` header style as WA-10 (muted band, 36px). The Actions header text is visually hidden: `<span style="position:absolute;left:-9999px">Actions</span>`.
- App: `TransactionsTable.tsx:97-105`. Plain `border-b text-xs` headers, and "Actions" is visible text.
- Fix: muted 36px header band and a screen-reader-only "Actions" label.
- Visual: confirmed (Main vs desktop-wallet: visible `Actions`, no band).

### WA-28: Date column has no sort indicator
- Category: missing element. Severity: low.
- Design: Main.dc.html l.178, `<th aria-sort="descending"><button>Date <svg chevron-down/></button></th>`.
- App: `TransactionsTable.tsx:98-106`. "Date" is plain text with no `aria-sort`.
- Fix: mark Date `aria-sort="descending"` with the chevron.
- Needs backend if the sort should toggle: `GET /api/v1/transactions` has no sort or order parameter (module `portfolio`). A static descending indicator needs nothing.
- Visual: confirmed (Main vs desktop-wallet).

### WA-29: Row height, font size and hover differ (transactions)
- Category: wrong style/token. Severity: medium.
- Design: `.ep-table` / `.ep-dense` give 13px text, 40px rows, `0 10px` padding and an accent hover. The date cell is `class="num"` (tabular).
- App: `TransactionsTable.tsx:20,36-37,94`, `text-sm` and `py-3 pr-4` with no hover. With the ticker line (WA-32) rows render about 61px tall (desktop-wallet.png).
- Fix: same as WA-11.
- Visual: corrected: app rows are about 61px (desktop-wallet), not 44px, because of the extra ticker line (WA-32) plus `py-3`; design rows are 40px (Main).

### WA-30: Type badge variants swapped
- Category: wrong style/token. Severity: medium.
- Design: Main.dc.html l.305, `typeClass: (type === 'Buy' || type === 'Sell') ? 'ep-badge-outline' : 'ep-badge-secondary'`.
- App: `TransactionsTable.tsx:39`, `variant={tx.type === "sell" || tx.type === "fee" ? "outline" : "secondary"}`. Buy is secondary and Fee is outline.
- Also: the app's secondary fill is blue-tinted (`index.css:28-29`, `--secondary: oklch(0.955 0.01 240)`, `--secondary-foreground: oklch(0.3 0.05 240)`), whereas the design's `--secondary` is neutral grey `#eceff3` with `#17212b` text.
- Fix: Buy and Sell outline; Dividend and Fee secondary, with the design's neutral secondary colours (part of WA-58).
- Visual: corrected: variants confirmed swapped (desktop-wallet: Sell outline, Buy filled), and the filled badge is also the wrong colour: the app's `--secondary` is blue-tinted (`index.css:28-29`, `oklch(0.955 0.01 240)` with a blue foreground), the design's is neutral grey `#eceff3` with `#17212b` text (Main: Dividend/Fee badges).

### WA-31: Badge geometry differs from `.ep-badge`
- Category: wrong style/token. Severity: low.
- Design: bundle.css `.ep-badge{height:22px;padding:0 8px;border-radius:var(--radius-sm)=4px;font-size:12px;font-weight:500}`. `.ep-badge-outline` uses a card background and `--border`.
- App: `components/ui/badge.tsx:7`, `rounded-md` (6px) `px-2 py-0.5` with no fixed height, and the outline variant has no card background.
- Fix: a 22px height, 4px radius and a card background for outline.
- Visual: confirmed in part (desktop-wallet badges have no fixed 22px box and look rounder); the card background on outline badges cannot be told apart on a white page.

### WA-32: Symbol cell shows the ticker line, which the design does not have
- Category: extra element. Severity: low.
- Design: Main.dc.html l.193, `<td>{{t.symbol}}</td>`: the name only.
- App: `TransactionsTable.tsx:44-48` shows the name plus a `text-xs` ticker line beneath it.
- Fix: show the name only.
- Visual: confirmed (desktop-wallet: `FAKE.DE` line under each name).

### WA-33: Fees on dividend and fee rows show "€ 0,00" instead of "—"
- Category: wrong copy. Severity: low.
- Design: Main.dc.html l.311,313,315,319. Dividend and Fee rows have `fees: '—'` (quantity and price are `'—'` too).
- App: `TransactionsTable.tsx:56`, `formatMoney(tx.fees)` always. `TransactionListItem.fees` is a non-null string.
- Fix: show "—" in the Fees cell for dividend and fee rows.
- Visual: not visible (the app shot has no dividend or fee rows).

### WA-34: Source shown as plain text instead of badges with icons
- Category: wrong style/token. Severity: high.
- Design: Main.dc.html l.199-200. Imports use `<span class="ep-badge ep-badge-secondary"><svg file/>{{t.source}}</span>` ("DEGIRO import", "IBKR import"). Manual uses `<span class="ep-badge ep-badge-outline"><svg pen/>Manual</span>`.
- App: `TransactionsTable.tsx:57`, `<td>{SOURCE_LABELS[tx.source]}</td>` as plain text.
- Fix: secondary badge with a file icon for imports, outline badge with a pen icon for Manual.
- Visual: confirmed (desktop-wallet: plain `Manual`; Main: badges with pen/file icons).

### WA-35: Row actions are text buttons instead of ghost icon buttons
- Category: wrong style/token. Severity: high.
- Design: Main.dc.html l.202-205, `ep-btn ep-btn-ghost ep-btn-icon` (32×32, transparent) with a pen icon (`aria-label="Edit transaction"`) and a trash icon (`aria-label="Delete transaction"`), 2px apart.
- App: `TransactionsTable.tsx:59-77`, two `variant="outline" className="h-8 px-3"` buttons with the visible text "Edit" and "Delete", `gap-2`. The app's aria-labels are more specific; keeping them is fine.
- Fix: ghost icon-only buttons (pen and trash). The Button component needs `ghost` and `icon` variants (see WA-55).
- Visual: confirmed (desktop-wallet: outline `Edit` / `Delete` text buttons).

### WA-36: Pager lacks the range text and page count; wrong placement and size
- Category: wrong structure. Severity: high.
- Design: Main.dc.html l.210-215, `.ep-pager` inside the table box with `border-top`. On the left, `1–10 of 63`. On the right, `Page 1 of 7` (13px) and two `ep-btn-outline ep-btn-sm` buttons (32px high): `‹ Previous` (chevron-left) and `Next ›` (chevron-right).
- App: `TransactionsSection.tsx:103-110`, `<nav className="mt-3 flex justify-end gap-2">` outside any box, with default-size (36px) outline buttons, no icons, no range text and no page count.
- Fix: a pager row in the box with the range, the page number and small buttons with chevrons.
- Needs backend: "of 63" and "Page 1 of 7" need a total count on `GET /api/v1/transactions` (module `portfolio`). With cursor pagination, the page number can be tracked client-side, but "of N" cannot.
- Visual: confirmed (desktop-wallet: two loose default-size buttons, no range, no page count, no chevrons).

### WA-37: Page size 25 vs design 10
- Category: wrong structure. Severity: low.
- Design: Main.dc.html l.211-212, `1–10 of 63` and `Page 1 of 7`, which implies 10 rows per page (l.309-320 lists 10 rows).
- App: `TransactionsSection.tsx:12`, `const PAGE_SIZE = 25;`.
- Fix: use a page size of 10, or confirm with the owner (this may be sample-driven).
- Visual: not visible (only four transactions in the app data).

## 5. Wallet screen > States

### WA-38: Loading state is plain text, not skeletons
- Category: missing state. Severity: high.
- Design: Main.dc.html l.81-97 (Loading.dc.html). A header-meta skeleton and button skeletons (l.52, 63). A performance-slot card with skeletons (176px). A Holdings table box: a 52px toolbar with a 90×18 skeleton, then five 16px bars (widths 34/92/96/90/88%). A Transactions box: a toolbar with a 120×18 skeleton, then eight bars. All use `aria-busy="true"` and `.ep-skel` (`--skeleton` colour, pulse).
- App: `WalletPage.tsx:118`, `<p>Loading holdings…</p>`. `TransactionsSection.tsx:85`, `<p>Loading transactions…</p>`. `components/ui/skeleton.tsx` exists but is unused here.
- Fix: render the skeleton layout described above.
- Visual: confirmed (Loading vs state-loading-wallet: `Loading performance…`, `Loading holdings…`, `Loading transactions…` text only). See also WA-61V.

### WA-39: Empty wallet is not a single empty-state card
- Category: missing state. Severity: high.
- Design: Main.dc.html l.68-78 (Empty.dc.html). The page shows only the header (meta "Nothing recorded yet", no actions) and one `ep-card` `ep-empty`: a 40px muted icon tile with the wallet icon, the `h2` `No transactions yet`, the paragraph `Import your history from DEGIRO or Interactive Brokers, or add a transaction by hand.`, and centred buttons **Import CSV** (`ep-btn-default`, upload icon) and **Add transaction** (`ep-btn-outline`, plus icon). There is no performance slot, Holdings box or Transactions box.
- App: when empty, the page still renders PerformanceSection's own empty card (`PerformanceSection.tsx:108-121`), the Holdings heading and badge plus a Card with only the paragraph (`WalletPage.tsx:40-47`), and the Transactions heading, filters and a Card "No transactions yet." (`TransactionsSection.tsx:91-98`). There are no Import or Add buttons in the card, and no icon.
- Fix: when holdings and transactions are both empty, render only the design's empty card (icon, title, text, Import CSV primary and Add transaction outline) under the header.
- Spec support: D05 line 33, "Empty wallet (point to Import and Add transaction)". This agrees with the design.
- Visual: confirmed (Empty vs empty-wallet: three sections, two `No transactions yet` messages, no icon, no buttons in a card).

### WA-40: Filtered no-match state lacks the table header and the in-box clear button
- Category: missing state. Severity: medium.
- Design: Main.dc.html l.218-221 (NoMatch.dc.html). The table header row stays (all nine column headings), followed by `ep-empty` (padding 32/24): `<p>No transactions match these filters.</p>` and `<button class="ep-btn ep-btn-outline ep-btn-sm">Clear filters</button>`. The title-row count reads `0 of 63`, and the toolbar shows the "Clear filters" link (l.171).
- App: `TransactionsSection.tsx:91-98`, a separate shadowed Card below the filters with only the sentence, left-aligned, no header row and no button.
- Fix: keep the header row and, inside the table box, centre the muted sentence with a small outline "Clear filters" button under it.
- Visual: corrected: confirmed, and in addition the design centres the sentence (muted) with the small outline button under it inside generous padding, while the app left-aligns the sentence in a separate shadowed card below the filters (NoMatch vs state-wallet-filter-no-match).

### WA-41: No-match copy is right, but the unfiltered "No transactions yet." duplicate is not in the design
- Category: extra element. Severity: low.
- Design: there is no "transactions empty but holdings shown" state; the empty wallet is covered by WA-39.
- App: `TransactionsSection.tsx:95`, `"No transactions yet."` when not filtered.
- Fix: covered by WA-39 (the whole-page empty state replaces it).
- Visual: confirmed (empty-wallet).

### WA-42: Error states not designed
- Category: missing state. Severity: low.
- Design: no error artboard in canvas.json (the nine boards are listed above).
- App: `WalletPage.tsx:119-123`, "Could not load holdings." `TransactionsSection.tsx:86-90`, "Could not load transactions." Both use `text-destructive`.
- Fix: none required against this design. Ask the owner for an error design, or use the design-system alert. Not verifiable.
- Visual: not visible (no error-state images on either side).

### WA-43: Stale-prices state not designed for the Wallet
- Category: missing state. Severity: low.
- Design: no stale artboard. The design system defines `.ep-age-stale` (warning tokens).
- App: `DataAgeBadge.tsx:45,48` (amber classes, a "Stale" word).
- Fix: use the `.ep-age-stale` token colours (see WA-19). The copy cannot be verified.
- Visual: not visible (no stale-state images on either side).

### WA-44: Performance section shown in the empty wallet
- Category: extra element. Severity: medium.
- Design: Main.dc.html l.100-109. The performance slot sits inside `hasData` only.
- App: `WalletPage.tsx:113-117` renders `PerformanceSection` unconditionally. When empty, it renders "No transactions yet" plus an Import link (`PerformanceSection.tsx:108-121`).
- Fix: hide PerformanceSection when the wallet is empty (the owning audit should agree).
- Visual: confirmed (Empty vs empty-wallet).

## 6. Add / edit transaction sheet

### WA-45: Sheet frame: width, surface, header block, close button and footer
- Category: wrong structure. Severity: high.
- Design: Main.dc.html l.231-274. The overlay is `background:var(--overlay)` (rgba(15,23,32,.40)). `aside.ep-sheet` is `width:var(--sheet-width)=480px`, popover background and `shadow-lg`. `.ep-sheet-head` (padding 24/24/16, bottom border) holds the `h2` title, a subtitle `<p class="ep-muted ep-small">Choose the type first; the fields change with it.</p>` and a ghost icon **Close** (X) button at top 20 / right 20. `.ep-sheet-body` has 24px padding and a 16px gap and scrolls. `.ep-sheet-foot` has 16/24 padding, a top border and buttons on the right.
- App: `TransactionFormSheet.tsx:235-295`. The overlay is `bg-black/40`. The form is `max-w-md` (448px), `bg-card`, `p-6`, one flex column. There is no subtitle, no Close button, no header/body/footer separation and no borders.
- Fix: rebuild with a 480px popover-surface sheet, a header (title, subtitle, X), a scrolling body and a bordered footer.
- Visual: confirmed (AddBuy vs state-wallet-add-buy: no subtitle, no X, no header or footer rule, narrower sheet).

### WA-46: Submit button label "Save" instead of "Add transaction"; Cancel variant
- Category: wrong copy. Severity: high.
- Design: Main.dc.html l.273, `<button class="ep-btn ep-btn-secondary">Cancel</button><button class="ep-btn ep-btn-default" …>Add transaction</button>`.
- App: `TransactionFormSheet.tsx:288-293`, Cancel is `variant="outline"` and submit reads `Save`.
- Fix: Cancel uses the secondary variant, and submit reads "Add transaction" in add mode. The design has no edit artboard, so the edit-mode label cannot be verified ("Save changes" is a guess).
- Visual: confirmed (AddBuy vs state-wallet-add-buy: white outline Cancel, `Save`).

### WA-47: Type is a native select instead of a segmented control
- Category: wrong structure. Severity: high.
- Design: Main.dc.html l.240-246. The label "Type" (13px, 500, foreground), then `div.ep-seg role="group" aria-label="Transaction type"` with four full-width buttons Buy / Sell / Dividend / Fee using `aria-pressed`. bundle.css `.ep-seg`: muted track, 3px padding, 28px buttons; the pressed one is a card background with `shadow-xs` and a border outline.
- App: `TransactionFormSheet.tsx:259-264`, `<SelectField label="Type" …>`, a native `<select>`.
- Fix: a four-button segmented control (disabled or locked in edit mode as the app does now).
- Visual: confirmed (AddBuy/AddDividend vs state-wallet-add-buy/-dividend: native select).

### WA-48: Date is a native date input instead of a text field with a calendar adornment
- Category: wrong style/token. Severity: medium.
- Design: Main.dc.html l.248-249. `<label>Date</label>` then `.ep-adorn` with a calendar icon at left and `input.ep-input.num` (`padding-left:34px`, left aligned) showing `21-11-2026` (dd-mm-yyyy).
- App: `TransactionFormSheet.tsx:265`, `<FormField label="Date" type="date">` (browser-native widget, locale-dependent display, no icon). It starts empty (l.191), whereas the design shows a prefilled date.
- Fix: a date field with the calendar icon adornment showing dd-mm-yyyy (a picker), prefilled with today for a new transaction. Prefilling with today is unverified; it is inferred from the sample.
- Visual: confirmed (AddBuy vs state-wallet-add-buy: native `02/11/2026` with slashes and a trailing picker icon; empty `dd/mm/yyyy` on open in desktop-wallet-add-transaction; design `21-11-2026` with a leading calendar icon).

### WA-49: Symbol picker: option text, placeholder copy and the missing "You hold N shares." help
- Category: missing element. Severity: high.
- Design: Main.dc.html l.251-255, l.321-322, l.327. `.ep-select-wrap` with an up/down chevron icon. The option text is `name · ISIN` (e.g. `Example S&P 500 UCITS ETF (Acc) · XS0000FAKE01`). The placeholder `Choose a symbol` is in muted colour. Under the field, `<p class="ep-help">You hold 640 shares.</p>` when a held symbol is chosen.
- App: `TransactionFormSheet.tsx:266-272`. Options are `s.name` only (l.270). The placeholder is `"Choose a Symbol"` (capital S), and `"None"` for fee. There is no held-shares help.
- Fix: options as "name · ISIN" (`SymbolView.isin` exists), placeholder "Choose a symbol", and a help line "You hold {shares} shares." from `GET /api/v1/holdings/{symbol_id}` or the holdings list (supported).
- Visual: confirmed (AddBuy/AddDividend vs app: name-only options, `Choose a Symbol` in foreground colour rather than muted, no `You hold N shares.`). The design also shows the help line for Dividend (AddDividend).

### WA-50: Buy/Sell fields not in a 2×2 grid; no € adornments, placeholders or help lines
- Category: wrong structure. Severity: high.
- Design: Main.dc.html l.257-266, `display:grid;grid-template-columns:1fr 1fr;gap:16px` with:
  - Quantity: `input.ep-input.num` (right-aligned), `placeholder="0"`.
  - Price: `.ep-adorn` with a `€` prefix, `placeholder="0,00"`.
  - Fees: a `€` prefix, help `Optional.`
  - Amount: a `€` prefix and a **disabled input** (muted background) with help `Calculated by the server from quantity and price.`, showing `—` when not computable (l.326-327).
- App: `TransactionFormSheet.tsx:273-285`. Quantity, Price and Fees are stacked single-column `FormField`s with no adornment, no placeholder, no help, and left-aligned input text (default `Input`). Amount is a `<p>` row "Amount … € x" shown only when a preview exists (l.278-283), so it is absent otherwise.
- Fix: a 2-column grid; € adornments on Price, Fees and Amount; placeholders; "Optional." under Fees; a disabled Amount input that is always visible, showing the preview or "—", with its help text. The preview is supported by `POST /api/v1/transactions/preview`.
- Visual: confirmed (AddBuy vs state-wallet-add-buy: single column, no € prefixes, Amount as a `Amount … € 500,00` text row; absent until a preview exists).

### WA-51: Dividend amount lacks the € adornment and help text
- Category: missing element. Severity: medium.
- Design: Main.dc.html l.268-270 (AddDividend), `<label>Amount</label>` with `.ep-adorn` `€` and `input.ep-input.num`, plus `<p class="ep-help">The dividend amount received, in euro.</p>`.
- App: `TransactionFormSheet.tsx:286`, `<FormField label="Amount" inputMode="decimal">` with no adornment and no help.
- Fix: add the € prefix, right-aligned numbers and the help line.
- Visual: confirmed (AddDividend vs state-wallet-add-dividend).

### WA-52: Field labels use 14px instead of 13px; gap 6px
- Category: wrong style/token. Severity: low.
- Design: bundle.css `.ep-field{gap:6px}`, `.ep-field > label{font-size:13px;line-height:18px;font-weight:500}`. Inputs are `height:36px`, `border:1px solid var(--input)` (#8b96a3), and `.ep-input.num{text-align:right}`.
- App: `components/FormField.tsx:17-19` and `TransactionFormSheet.tsx:109-111`, `gap-1.5` (6px, which matches) with `text-sm` (14px) labels. Numeric inputs are left-aligned.
- Fix: 13px labels and right-aligned numeric inputs.
- Visual: confirmed (labels visibly larger; numeric values left-aligned in state-wallet-add-buy).

### WA-53: Validation errors: copy, icon, colour and timing
- Category: wrong copy. Severity: high.
- Design: Main.dc.html l.253,260,262,327 (FormErrors.dc.html). Per-field `<p class="ep-error"><svg alert-circle/>…</p>` (12px, `--status-error-text`, 14px icon) with the exact copy `Choose a symbol.`, `Enter a quantity greater than 0.` and `Enter a price greater than 0.`. Invalid controls get `aria-invalid="true"` (destructive border). The symbol select shows the muted placeholder. Amount shows `—`. The submit button is **disabled** while errors exist (`submitDisabled: true`).
- App: errors come only from the server after submit (`TransactionFormSheet.tsx:28-36,231`, `lib/problem.ts:23-32` using the Pydantic `e.msg`). The backend rules are `Field(gt=0)` (`backend/src/app/portfolio/adapters/inbound/http.py:58-61`), so the text is Pydantic's default, not the design's copy. For empty fields (the design's FormErrors case) it is a type error, not a range error: state-wallet-form-errors.png shows `Input should be a valid date or datetime, input is too short`, `Input should be a valid UUID, invalid length: found 0` and `Input should be a valid decimal` (Quantity and Price); "Input should be greater than 0" appears only for a 0 or negative number. The Symbol select gets no error border (WA-63V). Errors render as `text-xs text-destructive` with no icon (`FormField.tsx:32-35`). Submit is disabled only while pending (l.291).
- Fix: map field refusals to the design sentences (client-side presence checks plus server `gt=0`), add the alert icon and `status-error-text` colour, and disable submit while the form has errors.
- Visual: corrected: the app's messages are worse than the report said. With the fields empty (state-wallet-form-errors) the server returns Pydantic type errors, not `Input should be greater than 0`: `Input should be a valid date or datetime, input is too short` (Date), `Input should be a valid UUID, invalid length: found 0` (Symbol), `Input should be a valid decimal` (Quantity, Price). The Symbol select gets no red border (WA-63V), there is a Date error the design cannot have (its date is prefilled, WA-48), no alert icon, and `Save` stays enabled.

### WA-54: Oversell shown as a form-level alert after save, with a date, instead of live under Quantity
- Category: wrong structure. Severity: high.
- Design: Main.dc.html l.326 (Oversell.dc.html). Sell is selected and the symbol help reads `You hold 40 shares.`. Under the Quantity field (`aria-invalid`) the `ep-error` reads `You hold 40 shares; you can't sell 55.` Amount shows `—` and submit is disabled. Since it appears before submitting, it is driven by the live preview.
- App: `TransactionFormSheet.tsx:29-31,254-258` shows a form-level `<p role="alert">` above the fields, only after a refused save. The copy is `You hold {held} shares on {date}; you can't sell {requested}.` (`features/wallet/refusals.ts:10`), which adds "on {date}". `usePreviewAmount` throws away the preview's 422 (`TransactionFormSheet.tsx:157-158`, `.catch(() => undefined)` plus `amount ?? null`).
- Fix: surface the preview's `NegativeHoldingProblem` under Quantity with the copy "You hold {held} shares; you can't sell {requested}.", show Amount as "—" and disable submit. The API supports this: `POST /api/v1/transactions/preview` returns 422 `NegativeHoldingProblem` with `held`, `requested` and `trade_date`.
- Spec support: D05 line 41, "Show the error "You hold 40 shares; you can't sell 55."" This agrees with the design (no date). `refusals.ts` is also used by the delete dialog, where a date may be wanted. Not a spec conflict.
- Visual: confirmed (Oversell vs state-wallet-oversell-before-save / -after-save: nothing before save, and the Amount row disappears instead of showing `—`; after save a red line above Type reads `You hold 40 shares on 2 nov 2026; you can't sell 9.999.` and Quantity gets no error border).

## 7. Delete confirmation dialog

### WA-55: Delete button not destructive; label and icon differ
- Category: wrong style/token. Severity: high.
- Design: Main.dc.html l.283, `<button class="ep-btn ep-btn-secondary">Cancel</button><button class="ep-btn ep-btn-destructive"><svg trash/>Delete transaction</button>` (`--destructive` #b42318 background).
- App: `DeleteTransactionDialog.tsx:68-80`. Cancel is `variant="outline"`; confirm is `variant="default"` (primary blue) with the label `Delete` and no icon. `components/ui/button.tsx:10-14` has no `destructive`, `ghost`, `link`, `sm` or `icon` variants, though the design system uses all of them.
- Fix: add destructive, ghost and sm/icon variants to Button; Cancel secondary; confirm destructive with the trash icon and the label "Delete transaction".
- Visual: confirmed (DeleteConfirm vs state-wallet-delete-confirm: primary-blue `Delete`, white outline Cancel, no icon).

### WA-56: Dialog title and description copy
- Category: wrong copy. Severity: high.
- Design: Main.dc.html l.281-282. Title `Delete this transaction?`. Description (muted): `Buy · 6 nov 2026 · 5 × Example S&P 500 UCITS ETF (Acc) · € 486,00 · Manual. Holdings and the plan are recalculated. This can't be undone.` The pattern is Type · date · qty × symbol · amount · source.
- App: `DeleteTransactionDialog.tsx:53-61`. Title `Delete transaction`. Body `Delete this {buy} of {symbol} on {date} ({amount})? Your holdings are recalculated.` (foreground colour, not muted). There is no quantity, no source and no "This can't be undone."
- Fix: use the design title and the "·"-separated summary line plus "Holdings and the plan are recalculated. This can't be undone." (`TransactionListItem` has `quantity` and `source`, so no backend is needed).
- Visual: confirmed (DeleteConfirm vs state-wallet-delete-confirm: `Delete transaction`; body in foreground colour).

### WA-57: Dialog frame: width, radius, surface, overlay and spacing
- Category: wrong style/token. Severity: low.
- Design: bundle.css `.ep-dialog{background:var(--popover);border-radius:var(--radius-xl)=12px;box-shadow:var(--shadow-lg);width:var(--dialog-width)=440px;padding:24px;gap:16px}`, no border. The overlay is `var(--overlay)`, and the description is `margin:6px 0 0`.
- App: `DeleteTransactionDialog.tsx:49,52`. The overlay is `bg-black/40`; the panel is `max-w-md` (448px) `rounded-lg` (8px) with `border` and `bg-card`; the buttons have `mt-5`.
- Fix: 440px, 12px radius, no border, popover surface, overlay token.
- Visual: confirmed (state-wallet-delete-confirm: visible border, smaller radius).

## 8. Shared tokens and components

### WA-58: Design tokens in index.css do not match the design system
- Category: wrong style/token. Severity: high.
- Design: `project/ds/etf-planner/tokens.css`. Examples: `--background:#f6f7f9`, `--foreground:#17212b`, `--primary:#1f3d63`, `--muted:#eff2f5`, `--muted-foreground:#57636f`, `--border:#dde2e8`, `--input:#8b96a3`, `--ring:#2f6db5`, `--destructive:#b42318`, `--gain:#157a3e`, `--loss:#b1361e`. There are also tokens the app lacks entirely: `--popover`, `--accent`, `--skeleton`, `--overlay`, `--status-{info,warning,error,success}{,-subtle,-text,-border}`, `--valuation-*`, `--shadow-*`, `--sheet-width:480px`, `--dialog-width:440px`, `--table-row-height:40px`, `--control-height(-sm)`. Fonts: `--font-sans:"IBM Plex Sans"…` and `--font-mono:"IBM Plex Mono"…`; body is 14px/20px.
- App: `index.css:11-57` uses different oklch values (e.g. `--primary: oklch(0.42 0.09 240)` and `--input: oklch(0.87 0.008 250)`, which is much lighter than #8b96a3), and sets `--font-ui: "Inter", …` (l.54-56). No mono font, and none of the missing tokens above. Status uses `--info/--success/--warning` only, and the valuation names differ (`--label-*`).
- Fix: replace the `:root` tokens with the design system's values and names, add the missing ones, and load IBM Plex Sans and Mono. This affects every screen, so coordinate with the other audits.
- Visual: confirmed (all pairs: Inter instead of IBM Plex Sans, teal-blue primary instead of navy `#1f3d63` on Add transaction/Save, input borders much lighter than the design's `#8b96a3`).

### WA-59: Button sizes and outline style differ from `.ep-btn`
- Category: wrong style/token. Severity: low.
- Design: `.ep-btn-outline{background:var(--card);border-color:var(--input);box-shadow:var(--shadow-xs)}` with hover accent. `.ep-btn-sm` is 32px high and 13px. `.ep-btn-icon` is 32×32.
- App: `components/ui/button.tsx:11-17`, outline is `border bg-card hover:bg-muted` (border uses `--border`, not `--input`; no shadow; muted hover). The sizes are only `default` (h-9) and `lg`.
- Fix: align the outline variant with the design (input border, xs shadow, accent hover) and add `sm` and `icon` sizes.
- Visual: confirmed (desktop-wallet: light-bordered, shadowless outline buttons; pager buttons at default height).

## 9. Backend gaps (summary)

### WA-60: Transaction totals for the header, title row and pager
- Category: needs backend. Severity: medium.
- Design: Main.dc.html l.50 (`63 transactions`), l.164 and l.342 (`63 transactions` / `0 of 63`), l.211-212 (`1–10 of 63`, `Page 1 of 7`).
- App/API: `openapi.json` `CursorPage_TransactionListItem_` has only `items` and `next_cursor`. `GET /api/v1/transactions` takes `symbol, type, source, from, to, cursor, limit`, with no count.
- Fix: add `total` (matching the filters) and an unfiltered total to the transactions list response, or a count endpoint, in module `portfolio`, then run `make codegen`.
- Visual: not visible (API gap; its symptoms are confirmed under WA-01, WA-23 and WA-36).

## 10. Found in the visual check

### WA-61V: Transaction filters render in the loading and empty states
- Category: wrong structure. Severity: medium.
- Images: wallet--Loading.png vs state-loading-wallet.png; wallet--Empty.png vs empty-wallet.png.
- Design: while loading, the Transactions box shows only a 120×18 title skeleton and eight bars, with no filter controls (Main.dc.html l.81-97). When empty, there is no Transactions box at all (WA-39).
- App: `features/wallet/TransactionsSection.tsx:72-84` renders `TransactionFilters` unconditionally, before the pending/empty checks (l.85, l.91), so the five labelled filter controls appear above `Loading transactions…` and above `No transactions yet.`.
- Fix: render the filters only when the list has loaded and the wallet has transactions; show the skeleton while pending.

### WA-62V: Filter selects size to their content and use native chevrons
- Category: wrong style/token. Severity: low.
- Images: wallet--Main.png vs desktop-wallet.png and state-loading-wallet.png / empty-wallet.png.
- Design: fixed widths 260 / 140 / 170 / 230px (Main.dc.html l.166-170), `.ep-select` with `appearance:none` and a muted chevron-down icon at the right (bundle.css l.104-106); placeholder text muted.
- App: `features/wallet/TransactionFilters.tsx:7-8,26` gives the selects no width, so the Symbol select is about 63px wide (`All`) while symbols are loading or absent, and about 165px once loaded: the row shifts. The browser's native select arrow is shown.
- Fix: fixed widths per WA-24, `appearance-none` and the chevron-down icon.

### WA-63V: Sheet Symbol select shows no error border
- Category: wrong style/token. Severity: medium.
- Images: wallet--FormErrors.png vs state-wallet-form-errors.png.
- Design: the Symbol select gets `aria-invalid="true"` and a destructive border (Main.dc.html l.16 `.ep-select[aria-invalid="true"]{border-color:var(--destructive)}`, l.253).
- App: `features/wallet/TransactionFormSheet.tsx:62-63` `selectClass` has no `aria-invalid:` styles (unlike `components/ui/input.tsx:10`), so although `aria-invalid` is set (l.116) the Symbol select keeps its normal border while Date, Quantity and Price turn red.
- Fix: add `aria-invalid:border-destructive aria-invalid:ring-destructive/20` to the select class (or build the select on the shared input styles).

### WA-64V: "No price yet" badge shown in the empty wallet
- Category: extra element. Severity: low.
- Images: wallet--Empty.png vs empty-wallet.png.
- Design: the empty wallet shows no Holdings box and no price-age badge.
- App: `features/wallet/WalletPage.tsx:33-38` always renders `DataAgeBadge`; with no prices it shows `No price yet` (`components/DataAgeBadge.tsx:26-35`) beside the Holdings heading.
- Fix: goes away with WA-39 (empty-state card only). Until then, hide the badge when there are no holdings.

### WA-65V: Content area narrower than the design's
- Category: wrong style/token. Severity: low.
- Images: wallet--Main.png vs desktop-wallet.png (and every other pair).
- Design: at 1440px the content fills the area right of the 240px sidebar with 32px gutters (x = 272 to 1408, about 1136px wide).
- App: `features/shell/AppShell.tsx:50` `mx-auto w-full max-w-6xl p-8` caps the content at 1152px including padding, so it runs from x = 304 to 1392 (about 1088px wide), making the Holdings and Transactions tables tighter. (The 256px vs 240px sidebar width is the shell's.)
- Fix: drop the `max-w-6xl` cap (or widen it) and keep 32px padding. This is shell-owned; coordinate with the shell audit.

---

## Could not verify
- **Edit mode**: the design has no edit artboard (title, submit label, which fields are locked). The app's "Edit transaction" title and locked Type/Symbol (`TransactionFormSheet.tsx:252,261,268`) could not be checked.
- **Fee-type form**: no Fee artboard. The app's "Symbol (optional)" label and "None" placeholder (`TransactionFormSheet.tsx:267,269`) could not be checked.
- **Sell artboard without error**: only the oversell variant shows Sell. It is assumed to use the same fields as Buy.
- **Error states** (holdings or transactions failed to load) and the **stale-prices** badge copy: not designed (WA-42, WA-43).
- **Delete refusal** (negative holding on delete): no artboard. The app shows a `role="alert"` line in the dialog (`DeleteTransactionDialog.tsx:62-66`).
- **Dark theme and phone width**: the design defines neither (tokens are "light theme only"; the spec says desktop-only).
- Whether the design's "—" for zero dividends (WA-18) means zero or "none received".
- Whether the date field should be prefilled with today (WA-48), and whether 10 rows per page (WA-37) is intended or sample-driven.
- Hover states other than those in bundle.css, and the focus ring colour of the date-range and select controls in the app, were not rendered or compared visually.
- The rendered design was not viewed in a browser. All findings WA-01 to WA-60 came from the markup, `renderVals()` and the CSS. They have since been checked against rendered images (see "Visual check").
