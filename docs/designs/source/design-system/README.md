A calm, precise planning tool for one careful private investor: when, how much and at what price to sell ETFs to fund withdrawals. It should feel like a good banking or portfolio tool, not a trading app. Light theme, desktop only (1280–1920 px), built with Tailwind CSS v4 + shadcn/ui, TanStack Table and Apache ECharts. Every token maps one to one onto a shadcn CSS variable or a Tailwind theme value; the Implementation section has the exact CSS and the ECharts theme.

## Content fundamentals

- **Language:** English UI text, Dutch number and date format (`€ 1.234,56`, `21 nov 2026`). See NumberFormat for every rule.
- **Voice:** plain, factual, second person only when telling the owner what to do ("Fix the file and upload it again."). No hype, no exclamation marks, no emoji, no "Great job". The app suggests; it never instructs or promises.
- **Casing:** sentence case for everything: titles, buttons, labels, column headers ("Withdrawal plan", "Record sale", "Avg cost").
- **Domain words exactly as in the glossary:** Symbol, Analysis period, Sell window ("Sell within" as the control label), Target prices (low / fair / high; **high is the suggested limit sell price**), Valuation score, Target source (Consensus or Default model), Yearly target. Labels are **Overpriced**, **On price**, **Underpriced**. Models are **Log-linear trend channel**, **Monte Carlo GBM**, **Record high / drawdown**, **Technical indicators**.
- **Buttons are verbs:** "Record sale", "Import CSV", "Add transaction", "Mark all as read", "Show as table".
- **Errors say what happened and what to do:** "You hold 40 shares; you can't sell 55.", "Unrecognised file format. Nothing was imported.", "Wrong username or password" (never which field).
- **Estimates are marked as estimates.** Every screen or panel that shows targets, scores or plans carries the AdviceNotice: "Estimates based on historical prices, not investment advice."
- **Fake data only** in designs, docs and tests: funds like "Example S&P 500 UCITS ETF (Acc)", "Example Tech Sector UCITS ETF", ISINs like `XS0000FAKE01`.

## Visual foundations

**Colour.** Neutral-first: cool grey surfaces (`background`, `card`, `muted`) with one deep navy `primary` for the main action, the active nav item and selected segments. Hue is spent on meaning, never decoration.

- Text: `foreground` for content, `muted-foreground` for labels, captions, ISINs and units. Both pass 4.5:1 on `background`, `card` and `muted`.
- **Valuation labels** are read from the seller's side. Overpriced is a *good moment to sell*, so it is green (`valuation-overpriced-*`, "go"); On price is neutral slate (`valuation-on-price-*`); Underpriced is a calm steel blue (`valuation-underpriced-*`, "hold"). No label is ever red. Each label always shows its word, plus a marker shape (diamond, dot, ring) as a third signal.
- **Gains and losses:** `gain` and `loss`, always with a `+` or `−` (U+2212) in the text. They share a lightness on purpose: the sign carries the meaning, the colour repeats it.
- **Model series:** `model-trend-channel` (blue), `model-monte-carlo` (amber), `model-record-high` (raspberry), `model-technical` (green), and `model-consensus` (navy). The four model hues pass a colour-vision-deficiency check across all pairs (worst pair ΔE 7.4 protan, so each fair line also has its own dash pattern). The **target source** is emphasised by weight, not by a new hue: stronger fill, 2px edges, a "(target)" suffix and an end label.
- **Status:** `status-info`, `status-warning`, `status-error`, `status-success`, each with `-subtle` (background), `-text` (text, ≥5.6:1 on subtle) and `-border`. They always come with an icon and words. Status colours are never reused as series colours.
- `destructive` is only for Delete and field errors.

**Typography.** IBM Plex Sans for all UI (it has true tabular figures and a sober, engineered feel), IBM Plex Mono for ISINs and reference IDs. Tabular numerals (`tnum`) are on everywhere numbers appear. Base text is `body` 14/20; dense tables use `small` 13/18; column headers and tile labels `caption` 12/16; card titles `card-title`; section titles `section-title` 18/28; page titles `page-title` 24/32; headline figures `kpi` 28/36 semibold. Numbers right-align in tables, units stay in the cell.

**Spacing and layout.** Tailwind's 4px scale. Card padding `space-5`, grid gap `space-4`, section gap `space-6`, page gutter `space-8`. The authenticated shell is a fixed 240px left sidebar (`sidebar-width`) and a content column up to 1440px (`content-max`). The Dashboard is a 12-column tile grid. Login and Register use a centred 400px card. See AppShell and AuthLayout.

**Shape and depth.** `radius` 8px base (shadcn `--radius: 0.5rem`): `radius-sm` badges, `radius-md` controls, `radius-lg` cards, `radius-xl` dialogs. Cards are a 1px `border` hairline plus `shadow-sm`; popovers and toasts `shadow-md`; dialogs and sheets `shadow-lg` over the `overlay` scrim. No gradients, no glass, no coloured left-border cards.

**States.** Hover: `accent` fill. Keyboard focus: a solid 2px `ring` outline with a 2px offset (≥4.9:1 on every surface). Disabled: 50% opacity plus a stated reason when it blocks progress. Loading: Skeleton in the shape of the content, never a spinner over a blank page; on recalculation only the affected parts turn to skeletons. Stale data: DataAgeBadge in warning style plus an InlineWarning at the page top.

**Charts.** One ECharts theme (`etfPlanner`) for every chart: recessive grid and axes, `foreground` price line, low–high bands as light areas with a dashed fair line, a dashed "Today" marker, legend toggles at the top, a zoom slider underneath, a tabular-figure tooltip. Every chart card has a Chart / Table toggle (Q9). See PriceProjectionChart.

**Motion.** Minimal: 150 ms for switches, popovers and sheets (shadcn defaults); skeleton pulse off under `prefers-reduced-motion`. Nothing animates figures.

## Iconography

`lucide-react` (shadcn's default set), 16px, stroke 1.75, `currentColor`. Icons sit left of labels and are decorative (`aria-hidden`) unless they are the only content of a button, which then gets an `aria-label`. Navigation: `layout-dashboard`, `wallet`, `calendar-range`, `upload`, `bell`, `settings`, `search`, `log-out`. Status: `info`, `alert-triangle` (warning), `alert-circle` (error), `check-circle` (success), `clock` (data age). No emoji. There is no logo: the wordmark is "ETF Sell Planner" in semibold `sidebar-primary` beside a small navy square mark.

## Using this system

- Build screens from shadcn/ui primitives with these tokens; app components (DataAgeBadge, ValuationBadge, ValuationGauge, AdviceNotice, KpiTile, Stepper, SellWindowInput, ChartCard) are thin compositions, no custom framework.
- The frontend shows values the backend computed. Formatting is the only transformation (`src/lib/format.ts`); totals, scores, staleness and suggestions come from the API.
- Accessibility (best effort, Q9): semantic headings and landmarks, visible focus, colour never the only signal, a table view for every chart, `role="meter"` on the gauge, `aria-sort` on sortable headers.
- Previews here use a small stand-in stylesheet (`components/bundle.css`, `ep-` classes) and helpers (`components/bundle.js`: formatting and icons) so they render without a build. They are reference pictures, not code to ship.
