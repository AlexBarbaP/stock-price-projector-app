---
id: "D00"
title: Design system
kind: design
depends_on: []
blocks: ["D01", "D02", "D03", "D04", "D05", "D06", "D07", "D08", "D09"]
prd_refs: [F33, F34, F35, F36, A11, Q9]
---
# D00 — Design system

> Design spec. Designed with Claude as a claude.ai Design artifact, then validated by the owner. Status lives in docs/BACKLOG.md. Every screen design (D01–D09) is built on this system, and no UI code is written before the designs it needs are `approved`.

## Goal

One visual language for every screen of the ETF sell-planning app, so that the screen designs agree with each other and the build agents can implement them with the chosen stack without guessing.

## Constraints from the PRDs and the stack

- **Stack:** React SPA with Tailwind CSS + shadcn/ui (Radix) components, TanStack Table for tables, Apache ECharts for charts. The design uses shadcn's component set and Tailwind's spacing and type scales, so tokens map one to one onto a Tailwind theme and shadcn CSS variables.
- **Desktop only (F34):** layouts for 1280–1920 px wide. No phone or tablet layouts.
- **Thin frontend (A11):** the design shows values the backend computed. No in-UI calculators.
- **Accessibility, best effort (Q9):** semantic structure, visible keyboard focus, colour never the only signal (labels always have text), and every chart has a table alternative.
- **Advice notice (F35):** a standard notice component for every screen showing targets or plans.
- **Fast (F36):** skeleton loading states, not spinners over blank pages.
- **Fake data only (W23):** mock-ups use made-up funds, ISINs and amounts. ISINs look like `XS0000FAKE01`, never a real fund's.

## What the design system holds

1. **Tokens:** colour (neutral surfaces, primary, the semantic colours below), typography, spacing, radius, shadows. Light theme, plus a dark theme if it costs little.
2. **Number styling:** tabular numerals in every table and figure. Formats for EUR amounts, share counts (whole numbers; a fractional holding shows its decimals with no trailing zeros), prices (2 to 4 decimals), percentages and signed changes (+/−, never colour alone; signed money puts the sign before the euro sign: "+€ 412,00", "−€ 412,00"; spec 14).
3. **Semantic colours:**
   - **Valuation labels:** overpriced / on price / underpriced. Overpriced means a *good moment to sell*, so don't use the usual "red = bad". Pick a scheme where overpriced reads as "sell opportunity", and always show the word next to the colour.
   - **Gains and losses:** positive and negative.
   - **Model series:** four models (Log-linear trend channel, Monte Carlo GBM, Record high / drawdown, Technical indicators), plus a stronger, highlighted style for the target source (consensus or default model).
   - **Status:** info, warning (stale data, too few data points), error, success.
4. **Components:** these are shadcn/ui parts unless noted. App navigation; page header; KPI tile (Dashboard); data table with sorting, totals row and pagination; form fields; select and segmented control (period presets, window unit); date range picker; dialog and sheet (record sale, add transaction); stepper (import); badge; **data-age badge** (e.g. "Prices as of 21 Nov, 18:35", warning style when stale); **valuation label badge**; **valuation gauge** (−100…+100 with the ±33 thresholds marked); **advice notice**; empty state; skeleton; toast; inline warning.
5. **Chart style:** an ECharts theme with axis, grid, tooltip and legend styles. Price line; low / fair / high **bands** projected past "today" (shaded area between low and high, fair as a dashed line); model toggles in the legend; zoom slider; a "today" marker. A table-alternative toggle on every chart.
6. **Layout:** the authenticated shell (navigation with unread badge, content width, page header pattern), the two-panel login layout, and the grid for Dashboard tiles.

## Design prompt

> Create a design system for a personal, desktop-only web app that plans when, how much and at what price to sell ETFs to fund withdrawals. There is one user, the owner: a careful private investor. The tone is calm, precise and trustworthy, like a good banking or portfolio tool, not a trading app. No hype, no neon, plenty of whitespace, dense where data needs it.
>
> It will be implemented with Tailwind CSS + shadcn/ui (Radix), TanStack Table and Apache ECharts, so express tokens as a Tailwind theme with shadcn CSS variables and use shadcn's component vocabulary. Desktop only, 1280–1920 px.
>
> Include:
> 1. Tokens: colours (neutrals, primary, semantic), typography (a clean UI sans with tabular numerals; numbers are central), spacing, radius, elevation. Light theme first; add dark only if cheap.
> 2. Number formatting examples: EUR amounts, whole share counts, prices, percentages, signed changes shown with +/− signs (never colour alone).
> 3. Semantic colours for valuation labels **overpriced / on price / underpriced**. Overpriced is a *good moment to sell* and underpriced a bad one, so avoid red-means-bad. The text label always accompanies the colour. Also colours for gains/losses, four model series (Log-linear trend channel, Monte Carlo, Record high / drawdown, Technical indicators) plus a highlighted "target source" style, and info/warning/error/success.
> 4. Components shown in their states: app navigation with an unread-notifications badge, page header, KPI tile, data table (sorting, totals row, pagination, empty state), form fields with validation errors, period preset segmented control (6M 1Y 3Y 5Y 10Y Max Custom), sell-window input (number + weeks/months/years), date range picker, dialog, side sheet, 5-step stepper, badges, a **data-age badge** (normal and stale), a **valuation label badge**, a **valuation gauge** from −100 (very cheap) to +100 (very expensive) with thresholds at ±33, an **advice notice** ("Estimates based on historical prices, not investment advice."), an inline warning, toast, skeleton loading.
> 5. A chart style for ECharts: a daily price line over years, with low / fair / high projection bands extending past a "today" marker to the end of a sell window (shaded low–high area, dashed fair line), one band per model in its series colour, toggleable from the legend, the target source's band emphasised; zoom slider; tooltip. Show the table-alternative toggle.
> 6. Layout patterns: authenticated shell with navigation (Dashboard, Wallet, Withdrawal plan, Import, Notifications, Settings), page width and header, Dashboard tile grid, and a simple centered auth layout.
>
> Use only fake data: invented fund names like "Example S&P 500 UCITS ETF (Acc)" and fake ISINs like XS0000FAKE01.

## Validation checklist (owner)

- [ ] The tone feels right for a calm planning tool.
- [ ] Label colours read correctly: overpriced = "sell opportunity", and every label has its text.
- [ ] Numbers are easy to scan: tabular figures, signs, EUR format.
- [ ] The four model colours plus the target-source highlight stay distinguishable in one chart.
- [ ] Every component the screen designs need is present.
- [ ] Tokens map onto Tailwind + shadcn, with nothing that needs a custom design framework.

## Out of scope

- Phone and tablet layouts (F34; revisited with spec 99).
- Logo and brand identity beyond a simple wordmark.
- Implementing the theme in code; that's part of 01 (app shell) once the design is approved.

## Decisions (owner, 2026-11-22)

1. **UI language and number format:** English UI text with Dutch number formatting (€ 1.234,56; dates 21 nov 2026).
2. **Dark theme:** light only now; tokens prepared so dark can follow.
3. **Navigation:** left sidebar.

## Design artifact

- Link: https://claude.ai/artifact/15oX62VhPAfB5EgHG1x4Df
- Approved on: 2026-11-22
