---
id: "D07"
title: Portfolio performance and Box 3 estimate
kind: design
depends_on: ["D00", "D05"]
blocks: ["06", "07"]
source_specs: ["06", "07"]
prd_refs: [F14, F15, F33, Q9]
---
# D07 — Portfolio performance and Box 3 estimate

> Design spec. Designed with Claude as a claude.ai Design artifact on the D00 design system, then validated by the owner. Status lives in docs/BACKLOG.md.

## Screens and content

- **Performance section on the Wallet (spec 06):**
  - A daily line chart of portfolio value against net amount invested, from the first transaction to today.
  - Zoom, a hover tooltip with exact values, and a table alternative (Q9).
  - An empty state when there are no transactions.
- **Box 3 estimate view (spec 07),** reached from the Wallet:
  - A year picker.
  - The portfolio value on 1 January, with a breakdown per symbol (shares × first-trading-day price).
  - That year's deemed return, tax-free allowance and rate, with a link to edit them in Settings.
  - The calculation steps: (value − allowance, floored at 0) × deemed return × rate = estimated tax.
  - Clearly marked as an estimate.
  - A missing-rates state for years without rates.

## Design prompt

> Using the D00 design system and the D05 Wallet design, design two pieces of a desktop-only ETF sell-planning app. Fake data only, EUR.
>
> 1. **Performance section** at the top of the Wallet: a line chart with two series, "Portfolio value" and "Net invested" (net invested steps up with each buy and down with each sale), daily from the first transaction in 2022 to today; zoom slider; tooltip with date and both values; a "Show as table" toggle switching to a paginated Date / Value / Net invested table. Frames: chart; table view; empty state ("No transactions yet").
>
> 2. **Box 3 estimate** page, reached from the Wallet: a year picker (2023–2026); a header marked "Estimate"; a table of holdings on 1 January (Symbol, Shares, Price on first trading day, Value) with total; a calculation card showing the steps: Value on 1 Jan €182,400 − tax-free allowance €57,000 = €125,400 base × deemed return 6.04% × rate 36% = estimated tax €2,727; a link "Edit rates for 2026 in Settings". Frames: filled estimate; a year with missing rates ("No Box 3 rates for 2027 yet — add them in Settings").

## Validation checklist (owner)

- [ ] The gap between value and net invested is easy to read.
- [ ] The Box 3 steps can be followed and checked by hand.
- [ ] "Estimate" is unmistakable.

## Design artifact

- Link: https://claude.ai/artifact/TjQNhHWQXAmmVEHoFXSCpS
- Approved on: 2026-11-22
