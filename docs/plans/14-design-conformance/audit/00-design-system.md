# Design-system conformance audit (D00)

Design sources (read in full):
- DS artifact `15oX62VhPAfB5EgHG1x4Df`: `project/README.md`, `project/tokens.json`, `project/implementation.md`, `project/components/bundle.css`, `project/components/bundle.js`, every `project/components/*/README.md` and `preview.html`.
- Installed copy in `ThjQRL6hdgPt9vUi7Jucns`: `project/ds/etfplanner/tokens.json` and `project/ds/etfplanner/components/bundle.css` have **the same sha256** as the DS artifact (`9b6b4fe5…`, `0b52e13c…`), so they are identical. `project/tokens.css` transcribes the same values and adds only `.span-1/2/9/10/11` grid helpers.

Code read: `frontend/src/index.css`, `frontend/src/components/ui/{badge,button,card,input,skeleton}.tsx`, `frontend/src/components/{DataAgeBadge,FormField}.tsx`, `frontend/index.html`, `frontend/package.json`, `frontend/components.json`, `frontend/src/main.tsx`, `frontend/src/lib/{format,useEchart}.ts`, plus greps and spot reads across `frontend/src/features/`.

Scope notes:
- **Theme:** the design is light only ("`.dark { … }` (not yet: light only, owner decision 2026-11-22)", implementation.md; tokens.json `themes: [light]`). The app is light only too (`index.css:4` declares the `dark` variant, no `.dark` block, no `dark:` classes). So there is no dark-theme finding.
- **Width:** the design is desktop only, 1280–1920 px (README "Light theme, desktop only"). It defines no phone layout, so this audit has no narrow-width findings.
- The name "ETF Sell Planner" vs "Stock Price Projector" is not reported, as instructed.

---

## A. Foundations: tokens

### DS-01 Colour token values: whole palette differs
- Area: colour tokens (`:root`). Category: wrong style/token. Severity: **high**
- Design: `project/implementation.md` `:root` / `tokens.json`: hex values, for example `--background: #f6f7f9`, `--foreground: #17212b`, `--primary: #1f3d63` (deep navy), `--secondary: #eceff3`, `--muted: #eff2f5`, `--muted-foreground: #57636f`, `--border: #dde2e8`, `--ring: #2f6db5`, `--destructive: #b42318`.
- App: `frontend/src/index.css:15-35` uses hand-picked oklch values with a different hue intent: `--primary: oklch(0.42 0.09 240)`, described in the comment at `index.css:8` as a "deep blue-teal primary". Also `--background: oklch(0.985 0.002 250)`, `--foreground: oklch(0.21 0.02 255)`, `--muted-foreground: oklch(0.5 0.02 255)`, `--secondary-foreground: oklch(0.3 0.05 240)` (the design has `{foreground}`), `--primary-foreground: oklch(0.985 …)` (the design has `#ffffff`), `--destructive: oklch(0.55 0.19 27)`.
- Fix: Replace the `:root` block with the implementation.md `:root` block verbatim, using the hex values.

### DS-02 `--input` is a light hairline, not a 3:1 control border
- Area: `input` token. Category: wrong style/token. Severity: **high**
- Design: tokens.json `input` `#8b96a3`: "Borders of inputs, selects, checkboxes and the segmented control (3:1 on card)".
- App: `index.css:22` `--input: oklch(0.87 0.008 250)`, a very light grey almost the same as `--border` (`oklch(0.91 …)`), so inputs barely show an edge.
- Fix: Set `--input: #8b96a3`.

### DS-03 Missing shadcn tokens: popover, accent, destructive-foreground, chart-1..5, sidebar-*
- Area: colour tokens. Category: missing element. Severity: **high**
- Design: implementation.md defines `--popover`, `--popover-foreground`, `--accent: #e5ebf2`, `--accent-foreground`, `--destructive-foreground`, `--chart-1..5`, `--sidebar: #eef1f4`, `--sidebar-foreground`, `--sidebar-primary`, `--sidebar-primary-foreground`, `--sidebar-accent: #e3e9f0`, `--sidebar-accent-foreground: var(--primary)`, `--sidebar-border`, `--sidebar-ring`, each with a `--color-*` mapping in `@theme inline`.
- App: none of these exist in `index.css:11-92`. `bg-accent`, `bg-popover` and `bg-sidebar` therefore resolve to nothing, and hover states use `hover:bg-muted` instead (for example `button.tsx:13`, `AppShell.tsx:29`).
- Fix: Add the missing variables and their `--color-*` theme mappings exactly as in implementation.md.

### DS-04 Status colours: one flat colour each instead of the 4-part sets
- Area: status-info/warning/error/success. Category: wrong structure. Severity: **high**
- Design: tokens.json `status-{info,warning,error,success}` with `-subtle`, `-text` and `-border`, for example warning `#b86e00` / `#fcf2df` / `#8a5100` / `#ecc98a`, info `#1e63a6` / `#e7f0fa` / `#174e85` / `#b9d1ea`.
- App: `index.css:32-35` has single `--info`, `--success`, `--warning` and `--destructive` tokens with no subtle, text or border variants. Features hard-code the Tailwind palette instead: `bg-amber-50 border-amber-400 text-amber-900` (`components/DataAgeBadge.tsx:45`, `features/valuation/DataAge.tsx:12`, `features/marketdata/SymbolPage.tsx:113`, `features/valuation/ValuationSection.tsx:84-88`), `text-amber-900` (`features/wallet/WalletPage.tsx:51`, `PortfolioValueTile.tsx:41`, `PerformanceSection.tsx:127`, `withdrawal/LongevityPanel.tsx:48`, `withdrawal/BaselinePanel.tsx:63`, `box3/Box3Page.tsx:14,117,133,207,216`), `bg-emerald-50 border-emerald-300 text-emerald-900` (`marketdata/SymbolSearch.tsx:106`), and `amber/sky/emerald-500/10` in `notifications/kinds.tsx:43-71`.
- Fix: Add the 16 `status-*` tokens and replace every raw `amber-*`, `emerald-*` and `sky-*` class with `status-*` utilities.

### DS-05 Valuation label colours: underpriced is amber, and the subtle/text/foreground variants are missing
- Area: valuation tokens. Category: wrong style/token. Severity: **high**
- Design: tokens.json `valuation-overpriced #1d7a45` / subtle `#e3f3e9` / text `#135e33` / foreground `#fff`; `valuation-on-price #6b7682` / `#edf0f3` / `#3f4954`; `valuation-underpriced #3b6694` ("Calm steel blue") / `#e6eef7` / `#2c4f75`. README: "Underpriced is a calm steel blue … No label is ever red."
- App: `index.css:42-44` names them `--label-overpriced: oklch(0.55 0.13 160)`, `--label-on-price: oklch(0.6 0.02 255)` and `--label-underpriced: oklch(0.65 0.13 70)`. Hue 70 is **amber/orange**, not steel blue. The token names differ (`label-*` instead of `valuation-*`) and there are no `-subtle`, `-text` or `-foreground` variants.
- Fix: Rename to `valuation-*` and add all 12 design values.

### DS-06 Gain/loss values differ, and the colours are never applied
- Area: gain / loss. Category: wrong style/token. Severity: **high**
- Design: tokens.json `gain #157a3e`, `loss #b1361e`: "Always with a + sign"; NumberFormat: "Put the sign in the text and colour it with `gain` / `loss` as a second signal." Preview DataTable: `<td class="r gain">`.
- App: `index.css:38-39` has `--gain: oklch(0.52 0.11 160)` and `--loss: oklch(0.55 0.17 27)`, but no feature uses `text-gain` or `text-loss` (a grep finds none). Signed figures render uncoloured, for example `features/wallet/HoldingsTable.tsx:49-51,96-97`.
- Fix: Set the hex values and apply `text-gain`/`text-loss` wherever a signed figure is shown.

### DS-07 Model series tokens: wrong names and wrong hues; the chart code uses other hex values again
- Area: model-* / chart-* tokens. Category: wrong style/token. Severity: **high**
- Design: tokens.json `chart-1 #1f6fb2` (trend, blue), `chart-2 #d08a00` (Monte Carlo, amber), `chart-3 #b5395f` (record high, raspberry), `chart-4 #2e9e6a` (technical, green), `chart-5 #1f3d63` (consensus, navy); `model-*` aliases; `target-source: {foreground}`, `target-source-subtle #e9eef5`; `chart-price/grid/axis/today/zoom/zoom-fill`.
- App: `index.css:47-51` has `--series-trend oklch(0.5 0.13 255)`, `--series-monte-carlo oklch(0.58 0.14 300)` (purple), `--series-drawdown oklch(0.62 0.13 45)` (orange), `--series-technical oklch(0.58 0.1 190)` (teal) and `--series-target`. These are unused. The charts hard-code yet other values in `features/valuation/labels.ts:42-45`: trend `#2563eb`, monte_carlo `#d97706`, record_high `#059669` (green, where the design has raspberry) and technical `#9333ea` (purple, where the design has green). None of the chart-grid, axis, today or zoom tokens exist.
- Fix: Add `chart-1..5`, `model-*`, `target-source*` and `chart-*` as in implementation.md, and read chart colours from the CSS variables.

### DS-08 Missing utility tokens: unread, skeleton, overlay
- Area: unread / skeleton / overlay. Category: missing element. Severity: medium
- Design: tokens.json `unread #1e63a6`, `skeleton #e6eaef`, `overlay rgba(15,23,32,0.40)`.
- App: none exist. `UnreadBadge.tsx:9` uses `bg-primary`, `ui/skeleton.tsx:6` uses `bg-muted`, and the overlays use `bg-black/40` (`wallet/TransactionFormSheet.tsx:240`, `wallet/DeleteTransactionDialog.tsx:49`).
- Fix: Add the three tokens and use `bg-unread`, `bg-skeleton` and `bg-overlay`.

### DS-09 Typography: Inter (not even loaded) instead of self-hosted IBM Plex Sans and Mono
- Area: font families. Category: wrong style/token. Severity: **high**
- Design: tokens.json `type.families.sans: "IBM Plex Sans", ui-sans-serif, system-ui, "Segoe UI", sans-serif` and `mono: "IBM Plex Mono", …`. implementation.md: `@import "@fontsource/ibm-plex-sans/400.css"` (also 500 and 600) and `@fontsource/ibm-plex-mono/400.css`, "Fonts are self-hosted with `@fontsource` (no runtime call to Google)".
- App: `index.css:54-56` sets `--font-ui: "Inter", ui-sans-serif, system-ui, …`. No font is imported anywhere (`index.html` has no link; `package.json` has no `@fontsource/*`), so the UI renders in the OS system font. `--font-mono` is not defined, so Tailwind's default mono applies.
- Fix: Add `@fontsource/ibm-plex-sans` and `@fontsource/ibm-plex-mono` (a new dependency, so the owner must approve it), import them, and set `--font-sans`/`--font-mono` as in implementation.md.

### DS-10 Body base size and tabular numerals
- Area: base typography. Category: wrong style/token. Severity: medium
- Design: implementation.md `body { @apply bg-background text-foreground font-sans text-sm antialiased; font-feature-settings: "tnum" 1; }`. README: "Base text is `body` 14/20 … Tabular numerals (`tnum`) are on everywhere numbers appear."
- App: `index.css:98-100` sets `body { @apply bg-background font-sans text-foreground antialiased; }` with no `text-sm`, so the base is the browser's 16px. `tnum` is applied only to `table, .tabular-nums, [data-numeric]` (`index.css:102-106`).
- Fix: Add `text-sm` and `font-feature-settings: "tnum" 1` to `body`.

### DS-11 The type scale is not encoded; headings use ad-hoc sizes
- Area: type styles (kpi, page-title, section-title, card-title, small, caption, mono). Category: wrong style/token. Severity: medium
- Design: tokens.json `kpi 28/36 600 -0.01em`, `page-title 24/32 600 -0.01em`, `section-title 18/28 600`, `card-title 14/20 600`, `small 13/18`, `caption 12/16 500 0.02em`, `mono 12/16`. implementation.md maps `kpi` to `text-[28px]/9` and `small` to `text-[13px]/[18px]`.
- App: KPI figures use `text-3xl` (30/36) (`features/marketdata/SymbolPage.tsx:95`, `features/valuation/ValuationSummary.tsx:82`). The page title uses `tracking-tight` (-0.025em, where the design has -0.01em) (`features/shell/PageHeader.tsx:16`). `CardTitle` has `leading-none font-semibold` and no size (`ui/card.tsx:29`). The 13px `small` size is not used anywhere for table cells (for example `HoldingsTable.tsx:67` `text-sm`).
- Fix: Use the design's sizes (`text-[28px]/9`, `text-2xl tracking-[-0.01em]`, `text-lg`, `text-sm font-semibold`, `text-[13px]/[18px]`, `text-xs font-medium tracking-[0.02em]`).

### DS-12 Mono font for ISINs and reference IDs is never used
- Area: mono. Category: wrong style/token. Severity: medium
- Design: README "IBM Plex Mono for ISINs and reference IDs"; DataTable "Symbol cell = name (500) over ISIN (`mono`, 11px)" (`.ep-sym span { font-family: var(--font-mono); font-size: 11px; line-height: 14px; }`).
- App: no `font-mono` anywhere in `features/` (grep count 0). The ISIN is `text-xs text-muted-foreground` (`features/wallet/HoldingsTable.tsx:43`).
- Fix: Render ISINs and reference IDs with `font-mono text-[11px]/[14px]` (12px in prose).

### DS-13 Shadows keep Tailwind defaults instead of the design's tinted shadows
- Area: shadow-xs/sm/md/lg. Category: wrong style/token. Severity: low
- Design: implementation.md `--shadow-sm: 0 1px 2px rgba(15,23,32,0.06), 0 1px 3px rgba(15,23,32,0.08)`, `--shadow-md: 0 4px 12px rgba(15,23,32,0.10), …`, `--shadow-lg: 0 16px 40px rgba(15,23,32,0.16), …`, mapped in `@theme inline`.
- App: no shadow tokens in `index.css`, so Tailwind's default black-based shadows apply.
- Fix: Add the four shadow variables and their `@theme` mappings.

### DS-14 Layout size tokens are missing
- Area: sidebar-width, content-max, header-height, control-height(-sm), table-row-height, sheet-width, dialog-width, auth-panel-width. Category: missing element. Severity: medium
- Design: tokens.json size tokens `240px`, `1440px`, `64px`, `36px`, `32px`, `40px`, `480px`, `440px`, `400px`.
- App: none are defined. The code uses other values instead: sidebar `w-64` = 256px (`AppShell.tsx:17`), content `max-w-6xl` = 1152px (`AppShell.tsx:50`), sheet `max-w-md` = 448px (`TransactionFormSheet.tsx:244`), dialog `max-w-md` = 448px (`DeleteTransactionDialog.tsx:52`), auth card `max-w-sm` = 384px (`auth/AuthLayout.tsx:8`). See DS-30 to DS-33.
- Fix: Add the size variables and use them: `w-60`, `max-w-[1440px]`, `sm:max-w-[480px]`, `max-w-[440px]`, `w-[400px]`.

### DS-15 Focus style: shadcn's soft 3px ring instead of a solid 2px outline with a 2px offset
- Area: focus state. Category: wrong style/token. Severity: medium
- Design: README "Keyboard focus: a solid 2px `ring` outline with a 2px offset"; implementation.md base `:focus-visible { @apply outline-2 outline-offset-2 outline-ring; }`.
- App: there is no global `:focus-visible` rule. Buttons and inputs use `focus-visible:ring-[3px] focus-visible:ring-ring/50`, a 50% opacity ring with no offset (`ui/button.tsx:7`, `ui/input.tsx:10`). InfoTip uses `focus-visible:outline-2` without the ring colour or an offset (`features/valuation/InfoTip.tsx:30`).
- Fix: Add the base `:focus-visible` rule and drop the `ring-[3px] ring-ring/50` classes.

### DS-16 Radius scale matches; usage drifts in components
- Area: radius. Category: wrong style/token. Severity: low
- Design: `--radius: 0.5rem`, `radius-sm` 4px for badges, `radius-md` 6px for controls, `radius-lg` 8px for cards, `radius-xl` 12px for dialogs and the auth panel.
- App: the scale is correct (`index.css:12,61-64`), but the components use the wrong steps: Card `rounded-xl` (`ui/card.tsx:9`), Badge `rounded-md` (`ui/badge.tsx:7`), DataAgeBadge `rounded-md` (`DataAgeBadge.tsx:24`), ValuationLabelBadge `rounded-md` (`ValuationLabelBadge.tsx:24`), Dialog `rounded-lg` (`DeleteTransactionDialog.tsx:52`). The individual components below have the details.
- Fix: Card `rounded-lg`, badges `rounded-sm`, dialogs `rounded-xl`.

### DS-17 No chart theme; canvas renderer instead of SVG
- Area: ECharts theme `etfPlanner`. Category: missing element. Severity: **high**
- Design: implementation.md `src/lib/echarts-theme.ts` with `registerTheme("etfPlanner", …)` and colours read from the CSS variables, `MODEL_DASH` patterns (trend `[6,4]`, monte_carlo `[2,3]`, record_high `[10,3,2,3]`, technical `[4,2]`, consensus `[8,4]`), and `renderer: "svg"`. Band opacity is 0.08 normally and 0.20 for the target source. The price line is `chart-price` (foreground). The Today marker is dashed `chart-today`.
- App: there is no theme file and no `registerTheme` (grep). `lib/useEchart.ts:14` calls `init(host, undefined, { renderer: "canvas" })`, and every chart imports `CanvasRenderer`. `ProjectionChart.tsx:51` uses area opacity `0.12` / `0.28`, a price line of `#64748b` (`:83-84`), a dotted marker (`:89`) and a target of `#0f172a` (`:97`). There are no per-model dash patterns.
- Fix: Add `lib/echarts-theme.ts` as specified and use theme `etfPlanner` with the SVG renderer everywhere.

---

## B. Number format (DS component "NumberFormat")

### DS-18 Signed and negative euro amounts put the sign after the euro sign
- Area: `format.ts` money. Category: wrong style/token. Severity: medium
- Design: NumberFormat README "Negative amount | U+2212 minus before the euro sign | `−€ 412,00`"; "Signed change | `+€ 412,00`, `−€ 87,15`". implementation.md `eurSigned` builds `sign + "€ " + amount`.
- App: `lib/format.ts:39-61` uses `Intl` `style: "currency"` with `nl-NL`, which yields `€ -412,00` → `€ −412,00`, and with `signDisplay: "exceptZero"` it yields `€ +900,00` (its own doc comment at `:59` says "€ +900,00").
- Fix: Build the strings as `sign + "€ " + abs` (implementation.md `eur`/`eurSigned`).

### DS-19 Percentages show 2 decimals instead of 1
- Area: `format.ts` percent. Category: wrong style/token. Severity: low
- Design: NumberFormat "Percentage | 1 dp (2 dp for tax rates) | `6,04%`" and "Signed percentage `+1,8%`, `−0,4%`"; implementation.md `pctSigned(v, dp = 1)`.
- App: `formatPercent` and `formatSignedPercent` use min/max 2 dp (`lib/format.ts:72-89`), so `+17,31%` appears where the design shows `+17,3%`.
- Fix: Default to 1 dp and pass 2 only for tax rates.

### DS-20 The data-age format includes the year
- Area: date-time format. Category: wrong copy. Severity: low
- Design: NumberFormat "Short date / data age | `21 nov`, `21 nov, 18:35`"; DataAgeBadge "Prices as of 21 nov, 18:35".
- App: `formatDateTime` includes `year: "numeric"` (`lib/format.ts:108-115`), so the badge reads "Prices as of 24 nov 2026, 13:00" (`DataAgeBadge.test.tsx:9`).
- Fix: Add a `dateTimeShort` format without the year for data age.

### DS-21 Share counts show up to 6 decimals instead of whole numbers
- Area: `format.ts` shares. Category: wrong style/token. Severity: low
- Design: NumberFormat "Shares | whole numbers, `.` thousands | `1.240`"; implementation.md `shares = nl(0)`.
- App: `lib/format.ts:63-70` uses `maximumFractionDigits: 6`.
- Fix: Use whole numbers in display. This is the owner's call: CLAUDE.md allows quantities up to 6 dp, which is a storage rule and not part of D00.

---

## C. shadcn primitives in `components/ui`

### DS-22 Button: missing variants and sizes; outline and secondary styled wrong
- Area: Button. Category: missing element / wrong style. Severity: **high**
- Design: Button README variants `default`, `outline`, `secondary`, `ghost`, `destructive`, `link`; sizes default `h-9`, `sm` `h-8` ("table toolbars and pagination"), `icon` 32×32. bundle.css `.ep-btn-outline { background: var(--card); border-color: var(--input); box-shadow: var(--shadow-xs) }`, `:hover { background: var(--accent) }`, `.ep-btn-default:hover { opacity: .9 }`, `.ep-btn-sm { height: 32px; padding: 0 12px; font-size: 13px }`, disabled `opacity: .5; cursor: not-allowed`.
- App: `ui/button.tsx:10-18` has only `default`, `secondary` and `outline`, with sizes `default` and `lg`. `lg` (`h-10 px-6`) is **extra**, and `ghost`, `destructive`, `link`, `sm` and `icon` are **missing**. Outline is `border bg-card hover:bg-muted`: the border uses the `border` token, not `input`, there is no `shadow-xs`, and the hover is muted instead of accent. Disabled uses `pointer-events-none`, so there is no not-allowed cursor.
  - Consequences: the Delete confirmation uses `variant="default"` (navy) for "Delete" (`wallet/DeleteTransactionDialog.tsx:69-71`), where the design uses `destructive`. Cancel is `outline` (`:66`), where the design uses `secondary`. Toolbar toggles use `secondary` or `outline` (`marketdata/PriceChart.tsx:107-115`, `wallet/PerformanceSection.tsx:92`), where the design uses `ghost`.
- Fix: Add the `ghost`, `destructive`, `link`, `sm` and `icon` variants, drop `lg`, and restyle outline to `border-input bg-card shadow-xs hover:bg-accent`.

### DS-23 Badge: no status variants; wrong radius and height; extra `default` and solid `destructive`
- Area: Badge. Category: missing element / wrong style. Severity: **high**
- Design: Badge README variants `outline`, `secondary`, `info`, `warning`, `error`, `success`, plus the count badge; implementation.md "Badge variants to add with `cva`: `info`, `warning`, `error`, `success`". bundle.css `.ep-badge { height: 22px; padding: 0 8px; border-radius: var(--radius-sm); font-size: 12px; line-height: 16px; font-weight: 500 }`, `.ep-badge-info { background: status-info-subtle; color: status-info-text; border-color: status-info-border }` (and the same pattern for the others), `.ep-badge-outline { background: var(--card); border-color: var(--border) }`, and a 12px icon slot.
- App: `ui/badge.tsx:7-16` uses `rounded-md` (6px instead of 4px), `py-0.5` (no fixed 22px height), and variants `default` (navy fill; not in the design), `secondary`, `destructive` (`bg-destructive text-white`, solid red; the design's `error` is the subtle fill) and `outline` (no `bg-card`). There is no info, warning or success variant. Hand-rolled substitutes: the Box 3 "Estimate" badge is an amber span (`features/box3/Box3Page.tsx:14`), where the design says `info` ("`info`: New, Estimate (Box 3 header)"). `BackendStatus.tsx:18,25` uses solid destructive badges.
- Fix: Rebuild the cva with `outline | secondary | info | warning | error | success`, `h-[22px] rounded-sm text-xs`, and the `[&_svg]:size-3` icon slot.

### DS-24 Card: radius, padding and title styles differ
- Area: Card. Category: wrong style/token. Severity: **high** (every card on every screen)
- Design: README "Cards are a 1px `border` hairline plus `shadow-sm`", `radius-lg` 8px, "Card padding `space-5`" (20px). bundle.css `.ep-card { border-radius: var(--radius-lg) }`, `.ep-card-head { padding: 16px 20px 0 }`, `.ep-card-body { padding: 16px 20px 20px }`. Card titles are `section-title` 18/28 600 (h2) or `card-title` 14/20 600 (h3).
- App: `ui/card.tsx:9` has `rounded-xl` (12px) and `py-6 gap-4`; `CardHeader` and `CardContent` use `px-6` (24px) (`:21,44`). `CardTitle` is `leading-none font-semibold` with no size (`:29`).
- Fix: `rounded-lg`; header `px-5 pt-4`, content `px-5 pb-5`; title `text-lg/7 font-semibold` with a `card-title` option.

### DS-25 Input: wrong border colour, focus ring and disabled state; no number alignment or € adornment
- Area: Input. Category: wrong style/token. Severity: medium
- Design: bundle.css `.ep-input { height: 36px; padding: 0 12px; border: 1px solid var(--input); border-radius: var(--radius-md); background: var(--card); box-shadow: var(--shadow-xs) }`, `:focus { outline: 2px solid var(--ring); outline-offset: 1px }`, `[aria-invalid] { border-color: var(--destructive) }`, `[disabled] { background: var(--muted); color: var(--muted-foreground) }` (no opacity), `.num { text-align: right }`, `.ep-adorn` € prefix. FormField README: "Number inputs right-align and show the unit as a prefix adornment (`€`)".
- App: `ui/input.tsx:10` has the right height and radius but uses `focus-visible:ring-[3px] ring-ring/50` and `disabled:opacity-50`. The `border-input` value is wrong (DS-02). There is no numeric or adornment support.
- Fix: Use a solid 2px ring outline, a disabled state of `bg-muted text-muted-foreground`, and add a `numeric` prop (right-aligned, tabular) plus a prefix-adornment slot.

### DS-26 Skeleton: wrong fill and radius; no reduced-motion handling; hand-rolled copies
- Area: Skeleton. Category: wrong style/token. Severity: medium
- Design: Skeleton README "Tokens: `skeleton` fill pulsing to `muted`, `radius-sm`"; "Pulse is disabled under `prefers-reduced-motion`"; "Set `aria-busy="true"` on the loading region". bundle.css `@keyframes ep-pulse { 50% { background: var(--muted) } }`, `@media (prefers-reduced-motion: reduce) { .ep-skel { animation: none } }`.
- App: `ui/skeleton.tsx:6` uses `animate-pulse rounded-md bg-muted` (opacity pulse, 6px radius, muted fill) and no `motion-reduce:animate-none`. Hand-rolled skeletons bypass it: `features/dashboard/DashboardPage.tsx:10-16` (`animate-pulse … rounded bg-muted`) and `features/notifications/NotificationsPage.tsx:48-54` (a local `Skeleton` function). Settings sections and plan panels show plain "Loading…" text instead (`settings/ValuationSection.tsx:368`, `MarketDataSection.tsx:98`, `WithdrawalSection.tsx:217`, `TaxationSection.tsx:260`, `withdrawal/LongevityPanel.tsx:176`, `withdrawal/BaselinePanel.tsx:190`), where the design says "Skeleton in the shape of the content".
- Fix: `bg-skeleton rounded-sm`, pulse to muted, `motion-reduce:animate-none`; reuse it everywhere.

---

## D. App components that exist but differ

### DS-27 DataAgeBadge: no icon, no muted fill, wrong copy, raw amber colours, no tooltip; duplicate component
- Area: DataAgeBadge. Category: wrong style / wrong copy. Severity: **high**
- Design: DataAgeBadge README "Normal: `muted` fill, clock icon, 'Prices as of 21 nov, 18:35'. Stale: warning colours, triangle icon … 'Stale: prices from 20 nov'"; "Use a shadcn `Tooltip` … with the full timestamp and source". bundle.css `.ep-age { height: 24px; gap: 6px; border-radius: var(--radius-sm); font-size: 12px; background: var(--muted); border: 1px solid var(--border) }`, stale = `status-warning-*`, icon 13px.
- App: `components/DataAgeBadge.tsx:23-53`: there is no icon, no `bg-muted` (transparent), the radius is `rounded-md`, and stale uses `border-amber-400 bg-amber-50 text-amber-900`. The copy is "Stale" + "Prices as of 24 nov 2026, 13:00 · 2 h old", where the design has "Prices as of 21 nov, 18:35" / "Stale: prices from 20 nov". The extra "· 2 h old" age text is not in the design. There is no tooltip. A second hand-rolled copy reads "Last close 2 h old" (`features/valuation/DataAge.tsx:5-18`).
- Fix: Match `.ep-age`/`.ep-age-stale` with the clock and alert-triangle icons, use the design copy, add the Tooltip, and remove `valuation/DataAge.tsx`.

### DS-28 FormField: label size, error styling, missing icon
- Area: FormField. Category: wrong style/token. Severity: medium
- Design: bundle.css `.ep-field > label { font-size: 13px; line-height: 18px; font-weight: 500 }`, `.ep-help { 12px/16px muted-foreground }`, `.ep-error { display:flex; gap:6px; 12px/16px; color: var(--status-error-text) }` with a 14px `alert-circle` icon.
- App: `components/FormField.tsx:18` label `text-sm font-medium` (14px); error `text-xs text-destructive` with no icon (`:33`).
- Fix: Label `text-[13px]/[18px] font-medium`; error `flex gap-1.5 text-xs text-status-error-text` with an `AlertCircle` 14px icon.

### DS-29 ValuationBadge: outline style instead of subtle fill; no marker shape, score slot or solid variant
- Area: ValuationBadge. Category: wrong structure / style. Severity: **high**
- Design: ValuationBadge README table: subtle background + `-text` colour; markers "filled diamond" / "filled dot" / "hollow ring"; optional score `+47`; a `solid` variant. bundle.css `.ep-val { height: 24px; gap: 6px; padding: 0 8px; border-radius: var(--radius-sm); font-size: 13px; font-weight: 500 }`, `::before` 8px marker (rotated square, circle, 2px ring), `.score { font-weight: 400 }`.
- App: `features/valuation/ValuationLabelBadge.tsx:6-30` uses `rounded-md border px-2 py-0.5 text-sm` with `border-label-* text-label-*`: a coloured outline, no fill, no marker, no score prop and no solid variant. Callers put the score outside the badge (`ValuationSummary.tsx:70-74`) and enlarge the badge with `text-xl` (`:66`). Underpriced shows in amber (DS-05).
- Fix: Rebuild it per `.ep-val*` with `label`, `score?` and `solid?` props, and move it to `components/`.

### DS-30 ValuationGauge: gradient track instead of three zones; wrong scale and labels
- Area: ValuationGauge. Category: wrong structure. Severity: **high**
- Design: ValuationGauge README "caption with the analysis period, the ValuationBadge, the score in `kpi` style … a three-zone track (… each label's subtle fill with a solid edge), the zone holding the score filled solid, a dark marker … a scale with −100, threshold values, 0, +100, and the end words 'Very cheap' / 'Very expensive'". bundle.css `.ep-gauge-track { height: 12px; grid; gap: 2px }`, `.ep-gauge-marker { width: 4px; height: 24px; top: -6px; box-shadow: 0 0 0 2px var(--card) }`. README "No gradients".
- App: `features/valuation/ValuationSummary.tsx:26` uses one `rounded-full bg-gradient-to-r from-label-underpriced/30 via-label-on-price/30 to-label-overpriced/30` bar at a fixed `w-64`, with 1px threshold ticks (`:28-35`) and a `w-1.5 h-5` marker (`:38`). The scale labels are "−100 cheap" / "−33 · +33" / "+100 expensive" (`:44-48`). There is no 0 tick, no period caption and no kpi score inside the gauge.
- Fix: Build the three-zone grid gauge from bundle.css `.ep-gauge*`.

### DS-31 AppShell / AppSidebar: width, colours, icons, active state, wordmark mark, footer items, content width
- Area: AppShell, AppSidebar. Category: wrong style / missing element. Severity: **high**
- Design: AppSidebar README "non-collapsible, `sidebar-width` 240px … nav items 36px with a 16px lucide icon and label … active item = `sidebar-accent` fill, `sidebar-accent-foreground` semibold text and a 3px `sidebar-primary` left bar … then **Search symbols** and **Log out** at the bottom"; icons `layout-dashboard`, `wallet`, `calendar-range`, `upload`, `bell`, `settings`, `search`, `log-out`. bundle.css `.ep-sidebar { background: var(--sidebar); padding: 16px 12px }`, `.ep-wordmark { font-size: 15px; font-weight: 600; letter-spacing: -.01em }` plus a 22px navy square mark (`.ep-wordmark i`), `.ep-nav a { color: var(--sidebar-foreground); font-weight: 500 }`. AppShell README: "Content column: `max-width: content-max` (1440px), centred, `space-8` (32px) side gutters, `space-6` (24px) top padding … The sidebar is fixed full-height; only the content scrolls." Not-built item: a "Soon" tag, `aria-disabled`.
- App: `features/shell/AppShell.tsx`:
  - The sidebar is `w-64` (256px) `bg-card p-4` (`:17`).
  - The wordmark is `text-sm` with no square mark (`:19-21`).
  - There are no nav icons (`:24-36`); `nav.ts` has no icon field.
  - Inactive items use `text-muted-foreground` (`:29`), where the design has sidebar-foreground. The active item uses `bg-secondary text-secondary-foreground` with no left bar and no semibold (`:30`). Hover is `bg-muted`.
  - The footer has the session identifier text (extra, `:42-46`) and Log out, but no "Search symbols" item.
  - The "Coming soon" badge (`:34`) is shown where the design has a "Soon" tag on a non-link.
  - The content is `max-w-6xl p-8` (1152px, 32px all round) (`:50`).
  - The sidebar is not fixed or sticky; the whole page scrolls.
- Fix: Rebuild per AppSidebar and AppShell: `w-60 bg-sidebar`, lucide icons, the active style, wordmark mark + 15px, a Search symbols footer item, a sticky full-height sidebar, and content `max-w-[1440px] px-8 pt-6`.

### DS-32 UnreadBadge (count badge): wrong fill and size
- Area: count badge. Category: wrong style/token. Severity: low
- Design: bundle.css `.ep-count { min-width: 20px; height: 20px; padding: 0 6px; border-radius: full; background: var(--unread); color: var(--primary-foreground); font-size: 12px; font-weight: 600 }`; AppSidebar `aria-label="3 unread"`.
- App: `features/notifications/UnreadBadge.tsx:9` uses `rounded-full bg-primary px-2 py-0.5 text-xs font-semibold` (navy instead of `#1e63a6`; no fixed 20px height).
- Fix: `bg-unread h-5 min-w-5 px-1.5`.

### DS-33 PageHeader: alignment, min height, meta and breadcrumb slots, letter-spacing
- Area: PageHeader. Category: wrong structure. Severity: medium
- Design: PageHeader README "optional breadcrumb, `page-title` h1, a meta line, and actions on the right … `header-height` min 64px; 24px gap to the first section". bundle.css `.ep-pagehead { align-items: flex-end; min-height: 64px }`, `.meta { display:flex; gap: 8px; font-size: 13px }`, `.ep-crumbs`.
- App: `features/shell/PageHeader.tsx:14` uses `items-start` with no min height. It has only `title`/`description`/`actions` props: no breadcrumb, and the description is a plain `text-sm` paragraph rather than a meta-node slot. The h1 uses `tracking-tight` (`:16`).
- Fix: Add `items-end min-h-16`, breadcrumb and meta-node props, the 13px meta, and `tracking-[-0.01em]`.

### DS-34 AuthLayout: background, card width, wordmark
- Area: AuthLayout. Category: wrong style/token. Severity: medium
- Design: AuthLayout README "small wordmark above a 400px card (`auth-panel-width`, `radius-xl`) on `background`". bundle.css `.ep-auth { background: var(--background); padding: 48px }`, `.ep-auth-card { width: 400px; padding: 32px; gap: 20px; shadow-sm }`, wordmark with the square mark.
- App: `features/auth/AuthLayout.tsx:6-8` uses `bg-muted` instead of `background`, `max-w-sm` (384px) and a `text-sm` wordmark with no mark. The inner gap is not set.
- Fix: `bg-background p-12`, card `w-[400px] flex flex-col gap-5`, a shared Wordmark component with the mark.

### DS-35 AdviceNotice: plain text instead of the block/inline component
- Area: AdviceNotice. Category: missing element. Severity: medium
- Design: AdviceNotice README "Block (`muted` fill, info icon, `caption`-size text) … Inline (no fill) … `role="note"`". bundle.css `.ep-advice { gap: 8px; padding: 8px 12px; border-radius: var(--radius-md); background: var(--muted); color: var(--muted-foreground); font-size: 12px }`, with a 14px info icon.
- App: there is no component; the text is rendered as a plain `<p>` in three places with differing sizes and no icon or role: `features/withdrawal/PlanBits.tsx:13` (`text-sm`), `features/valuation/ValuationSection.tsx:156` (`text-sm`), `features/valuation/LabelsTile.tsx:41` (inherited size).
- Fix: Add `components/AdviceNotice.tsx` (block and inline variants) and use it in all three places.

### DS-36 InfoTooltip: not inverted, wrong trigger
- Area: InfoTooltip. Category: wrong style/token. Severity: low
- Design: InfoTooltip README "content … inverted (`foreground` background, `background` text)"; the trigger is a ghost icon button (24×24) with the `info` icon. bundle.css `.ep-tip-body { background: var(--foreground); color: var(--background); font-size: 12px; padding: 8px 12px; border-radius: var(--radius-md); max-width: 320px; shadow-md }`.
- App: `features/valuation/InfoTip.tsx:60` uses `bg-background text-foreground border` (not inverted) and `w-72` (288px). The trigger wraps arbitrary children with no info icon. It is hand-rolled instead of a shadcn/Radix Tooltip.
- Fix: Use an inverted style and the info-icon ghost trigger; move it to `components/ui/tooltip`.

### DS-37 Notification kind icons and tones use the raw palette and different icons
- Area: NotificationItem. Category: wrong style/token. Severity: medium
- Design: NotificationItem README "actionable kinds (Limit price reached, New plan month) use `primary` on `target-source-subtle`; Valuation label changed is neutral; warnings … warning tones; errors … error tones". bundle.css `.kind` (muted / `act` / `warn` / `err`), 32px `radius-md` tile. Preview icons: `target`, `alert-triangle`, `alert-circle`, `tag`.
- App: `features/notifications/kinds.tsx:24-74`. Limit price reached is `bg-emerald-500/10 text-emerald-600` (the design has primary on target-source-subtle). New plan month and Valuation label changed are `bg-sky-500/10 text-sky-600` (the design has New plan month = actionable primary and label changed = neutral muted). Warnings are `amber-500/10 text-amber-600`, and errors are `bg-destructive/10 text-destructive` instead of the status-error tokens. The icons differ from the design: `OctagonAlert`, `RefreshCwOff`, `CloudOff`, `Scale` and `CalendarDays` instead of `alert-circle`, `alert-triangle` and `tag`.
- Fix: Map the kinds to the four `.kind` tones with the design icons.

### DS-38 Toast hand-rolled: no status icon; wrong title weight
- Area: Toast. Category: missing element / wrong style. Severity: medium
- Design: Toast README "shadcn `Sonner` toast, bottom-right … Title in `body-strong` … success auto-dismiss after 5 s". bundle.css `.ep-toast { width: 356px; padding: 16px; gap: 12px; border; radius-lg; shadow-md }`, a `check-circle` icon in `status-success`, `b { 14px/20px 600 }`.
- App: there is one bespoke toast, `features/settings/SettingsSaved.tsx:7-20` (`px-4 py-3 text-sm`). It has no success icon, no bold title and no auto-dismiss, and it exists only for Settings. There is no Sonner dependency.
- Fix: Add a Toast component (shadcn `sonner` = a new dependency, so the owner must approve it) styled per `.ep-toast`.

---

## E. Design-system components with no counterpart in `components/ui` (hand-rolled or absent)

### DS-39 Missing shadcn primitives and DS app components
- Category: missing element. Severity: **high** (as a group)
- Design: implementation.md "shadcn/ui components used: `button`, `badge`, `card`, `table`, `input`, `label`, `form`, `select`, `command` + `popover`, `toggle-group`, `calendar` + `popover`, `dialog`, `alert-dialog`, `sheet`, `alert`, `sonner`, `skeleton`, `progress`, `tooltip`, `switch`, `radio-group`, `sidebar`, `separator`, `breadcrumb`. App components: `DataAgeBadge`, `ValuationBadge`, `ValuationGauge`, `AdviceNotice`, `KpiTile`, `Stepper`, `SellWindowInput`, `DataTable`, `ChartCard`, `EmptyState`, `Timeline`, `NotificationItem`, `FileDropZone`."
- App: `components/ui/` holds only badge, button, card, input and skeleton. `package.json` has only `@radix-ui/react-slot` (no other Radix packages, no TanStack Table, no react-day-picker, no sonner, no react-hook-form). What the screens do instead:

| DS component | Where the code hand-rolls it (or nothing) |
| --- | --- |
| Table / DataTable (muted header row, 40px rows, 13px, hover `accent`, sortable `aria-sort` headers, tfoot with muted fill and 2px `input` rule, pagination "1–25 of 140") | Raw `<table>` in 13 files: `wallet/HoldingsTable.tsx` (header `border-b text-xs`, no muted fill, `py-3`, `:67-92`), `wallet/TransactionsTable.tsx`, `wallet/PerformanceSection.tsx`, `marketdata/SymbolsTable.tsx`, `marketdata/PriceChart.tsx`, `valuation/BandsTable.tsx`, `valuation/ComparisonTable.tsx`, `import/RowsTable.tsx`, `withdrawal/WithdrawalPlanPage.tsx`, `withdrawal/BaselinePanel.tsx`, `withdrawal/LongevityPanel.tsx`, `box3/Box3Page.tsx`, `settings/TaxationSection.tsx` |
| Select (input-styled trigger, chevron, popover menu with check) | Native `<select>` in `box3/Box3Page.tsx`, `settings/ValuationSection.tsx`, `wallet/TransactionFilters.tsx`, `wallet/TransactionFormSheet.tsx`, `valuation/ValuationControls.tsx` |
| SegmentedControl (`.ep-seg`: muted track, selected segment on card with shadow-xs, suggested dot) | Rows of `Button`s with `aria-pressed`: `marketdata/PriceChart.tsx:96-104` (default/outline), `valuation/ValuationControls.tsx:77,99,110`; All/Unread as `role="tablist"` buttons secondary/outline in `notifications/NotificationsPage.tsx:161-173`; the Chart/Table toggle as a single `secondary` button (`PriceChart.tsx:107`, `PerformanceSection.tsx:92`, `valuation/ValuationSection.tsx:122`) where the design has a two-segment control "Chart | Table" |
| Dialog / AlertDialog (440px, `radius-xl`, `shadow-lg`, overlay, Cancel `secondary` + `destructive` action; title is the question "Delete this transaction?") | `wallet/DeleteTransactionDialog.tsx:44-75`: `max-w-md rounded-lg bg-black/40`, title "Delete transaction", Cancel `outline`, Delete `default` |
| Sheet (480px, header with close button, scrollable body, sticky footer) | `wallet/TransactionFormSheet.tsx:235-245`: `max-w-md` (448px) form, `bg-black/40`, no sticky footer/header split |
| Alert / InlineWarning (4 tones, icon, title, subtle fill + border, `radius-lg`) | Plain `<p role="alert" className="text-sm text-destructive">` in about 40 places (for example `auth/LoginPage.tsx:63`, `settings/*`, `withdrawal/*`, `wallet/*`) and bordered divs `rounded-md border border-destructive p-3` (`import/ConfirmStep.tsx:24,97`, `import/PreviewStep.tsx:41`, `import/UploadStep.tsx:74`); warnings in raw amber text (DS-04); success in raw emerald (`marketdata/SymbolSearch.tsx:106`) |
| ProgressBar (8px, primary fill + hatched projected segment, figures line) | Native `<progress>` in `withdrawal/WithdrawalPlanPage.tsx:54-59` and `withdrawal/PlanTiles.tsx:104` (browser-styled, no projected segment) |
| Stepper (numbered circles, check for done, 2px primary ring for current, connector line, blocked state) | `import/ImportPage.tsx:18-32`: an `<ol>` of text "1. Upload" with bold for the current step only |
| EmptyState (40px muted icon tile, `section-title`, sentence, actions, 48px padding) | Ad-hoc text: `wallet/PerformanceSection.tsx:110`, `wallet/TransactionsSection.tsx:95`, `notifications/NotificationsPage.tsx:184` |
| KpiTile (label 13px + right slot, `kpi` 28/36 figure, sub line) | No shared component; Dashboard tiles each lay out their own (`dashboard/`, `wallet/PortfolioValueTile.tsx`, `valuation/LabelsTile.tsx`, `notifications/UnreadNotificationsTile.tsx`, `marketdata/SymbolsTile.tsx`) |
| Tooltip | Hand-rolled `valuation/InfoTip.tsx` (DS-36) |
| Toast (sonner) | Hand-rolled `settings/SettingsSaved.tsx` (DS-38) |
| Label, Switch, RadioGroup (bordered option cards: selected = primary border on target-source-subtle) | Raw `<label>` in FormField; `type="radio"` inputs in `settings/ValuationSection.tsx:215,224` and `import/MatchStep.tsx:69` |
| DateRangePicker / Calendar | None (no `react-day-picker`); custom ranges go through other inputs in `valuation/ValuationControls.tsx` |
| Combobox (Command + Popover) | None; `marketdata/SymbolSearch.tsx` is its own list |
| Sidebar, Separator, Breadcrumb | None (AppShell hand-rolled, DS-31; no breadcrumb on the Symbol and Box 3 screens) |
| SectionNav (Settings: vertical list, accent current) | Not verified in detail; `settings/SettingsPage.tsx` / `sections.ts` implement their own |
| SellWindowInput, ChartCard, Timeline, NotificationItem, FileDropZone | No shared components; built inline in `valuation/ValuationControls.tsx`, the chart files, `withdrawal/WithdrawalPlanPage.tsx:234` (`<ol>` history), `notifications/NotificationsPage.tsx`, `import/UploadStep.tsx` |

- Fix: Add the shadcn primitives (each Radix package is a new dependency, so the owner must approve them) and the DS app components in `components/`, then replace the hand-rolled copies.

---

## F. Icons, logo, favicon, title

### DS-40 Icons are almost unused
- Area: iconography. Category: missing element. Severity: medium
- Design: README "`lucide-react` … 16px, stroke 1.75 … Icons sit left of labels". Navigation and status icons are listed (`info`, `alert-triangle`, `alert-circle`, `check-circle`, `clock`). Buttons carry icons ("Record sale" with check, "Import CSV" with upload).
- App: `lucide-react` is installed (`package.json`), and `components.json` has `"iconLibrary": "lucide"`, but only two files import it (`features/notifications/kinds.tsx`, `features/settings/SettingsSaved.tsx`). The nav, alerts, data-age badge, buttons, empty states and stepper have no icons. No default `strokeWidth={1.75}` is set anywhere.
- Fix: Use lucide at 16px with stroke 1.75 per the README mapping.

### DS-41 Wordmark mark missing
- Area: wordmark. Category: missing element. Severity: low
- Design: README "There is no logo: the wordmark is … in semibold `sidebar-primary` beside a small navy square mark"; bundle.css `.ep-wordmark i { width: 22px; height: 22px; border-radius: var(--radius-sm); background: var(--sidebar-primary) }` with a white check-like stroke inside.
- App: text only, in `AppShell.tsx:19-21` and `auth/AuthLayout.tsx:7`.
- Fix: Add a shared `Wordmark` with the 22px mark and 15px semibold text.

---

## Spec conflicts

None found where `docs/specs/D00-design-system.md` requires what the app does and contradicts the design. For the owner's information:
- D00 line 38 says "the two-panel login layout", but the design's AuthLayout README chooses the centred layout ("the centred layout is the standard"). The app is centred, so it matches the design.
- DS-21 (whole shares) touches the CLAUDE.md rule "share quantities up to 6 dp" (a rounding and storage rule, not D00). The owner decides how this applies to display.

## Could not verify / not specified

- **Favicon:** the design specifies no favicon or app icon (the README says only "There is no logo"). The app has none (`frontend/index.html` has no `<link rel="icon">`, and there is no `frontend/public/`). Not reported as a deviation. A favicon from the navy square mark would be consistent with the design.
- **`<title>`:** `index.html:6` "Stock Price Projector" (correct name; the design defines no title format).
- **Exact oklch-to-hex comparisons:** I compared token intent and named hue, not computed colour distance. Every app value is a different literal from the design hex, so each needs replacing regardless.
- **SectionNav, KpiTile and SellWindowInput internals:** I confirmed no shared component exists but did not audit each screen's inline markup (that belongs to the screen slices).
- **Rendered behaviour:** nothing was run, so focus visibility, the sticky sidebar, chart rendering and real font fallback were judged from source only.
- **Phone width and dark theme:** not defined by the design (desktop only, light only), so not audited.
