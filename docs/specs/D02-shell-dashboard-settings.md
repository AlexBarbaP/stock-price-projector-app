---
id: "D02"
title: App shell, Dashboard and Settings
kind: design
blocks: ["01", "02", "03", "04", "07", "08", "10"]
source_specs: ["01", "02", "04", "07", "08", "10"]
prd_refs: [F3, F12, F19, F20, F21, F23, F25, F33, F34, F35]
---
# D02 — App shell, Dashboard and Settings

> Design spec. Designed with Claude as a claude.ai Design artifact on the D00 design system, then validated by the owner. Status lives in docs/BACKLOG.md.

The shell, the Dashboard and Settings are built step by step: 01 builds the shell and empty frames, then each spec adds its tile or settings section. The design shows the **finished** Dashboard and Settings, so every later spec implements its piece against one picture.

## Screens and content

- **App shell (spec 01):** navigation to Dashboard, Wallet, Withdrawal plan, Import, Notifications and Settings, with an unread badge on Notifications (02). Not-yet-built screens show as "coming soon". A log-out action. The Symbols search entry point (spec 03 addition) is reachable from Wallet and Dashboard.
- **Dashboard (landing page)** tiles:
  - **Portfolio value** (04): total value, unrealized gain € and %, data-age badge.
  - **Yearly progress** (10): withdrawn so far / yearly target, projected year-end total, progress bar.
  - **This month's plan** (10): suggested amount, the ETF(s) to sell, whole shares, limit price, and a **Record sale** quick action. Advice notice.
  - **Valuation labels** (08): one row per held ETF with label badge and score, linking to the Symbol screen.
  - **Unread notifications** (02): count plus the latest 3.
- **Settings**, one section per module:
  - Account (01): change password.
  - Market data (03): minimum quote refresh interval.
  - Valuation (08): target source (consensus with per-model weights, or one default model), label thresholds (±33), suggested period per window range, model parameters (k for the trend channel, Monte Carlo paths, Bollinger length/σ, RSI length), minimum data points per model.
  - Withdrawal (10): yearly target €, "dividends count toward target" toggle, valuation scaling (×1.5 overpriced, ×0.75 on price, ×0 underpriced).
  - Taxation (07): Box 3 rates per year (deemed return, tax-free allowance, rate), with a table of years.

## States

- **Dashboard:** first-run empty state (no transactions yet: point to Import and manual entry; no yearly target: point to Settings), loading skeletons, stale-data badge.
- **Settings:** saved toast, validation error.
- **Record sale:** the quick action opens the record-sale sheet (designed in D09).

## Design prompt

> Using the D00 design system, design the **authenticated app shell**, the **Dashboard** and the **Settings** screen of a desktop-only, single-user ETF sell-planning app. All data fake (funds like "Example S&P 500 UCITS ETF (Acc)", "Example Tech Sector UCITS ETF", ISINs like XS0000FAKE01; EUR only).
>
> **Shell:** navigation with Dashboard, Wallet, Withdrawal plan, Import, Notifications (unread badge, e.g. 3) and Settings; log-out; page header pattern.
>
> **Dashboard** (landing page after login), a tile grid:
> 1. Portfolio value: € total, unrealized gain € and %, "Prices as of 21 Nov, 18:35" data-age badge.
> 2. Yearly progress: withdrawn €14,200 of €24,000 target, projected year-end €22,900 (a soft target, shortfall allowed), progress bar.
> 3. This month's plan: "Sell 12 shares of Example S&P 500 UCITS ETF at limit €98.40" (≈ €1,180), a second line if two ETFs are needed, a primary **Record sale** button, and the advice notice "Estimates based on historical prices, not investment advice."
> 4. Valuation labels: one row per held ETF with an overpriced / on price / underpriced badge and score (−100…+100), linking to its Symbol page.
> 5. Unread notifications: count and the three latest (e.g. "Example Tech Sector ETF reached this month's limit price €61.20", "Label changed to overpriced", "Price update failed — using stored data").
> Also a "Search symbols" entry point.
> Frames: filled Dashboard; first-run empty Dashboard (no transactions: "Import from DEGIRO or IBKR" / "Add a transaction"; no yearly target: "Set your yearly target"); loading skeleton; stale-data warning badge.
>
> **Settings**, one section per area with section navigation:
> - Account: change password (current, new, confirm).
> - Market data: minimum quote refresh interval (minutes).
> - Valuation: target source radio (Consensus with per-model weight inputs for the four models, Monte Carlo weight shown as 0 in the score; or one Default model select), overpriced/underpriced thresholds (+33 / −33), suggested analysis period per sell-window range (≤1 month → 1Y, ≤6 months → 3Y, ≤2 years → 5Y, longer → Max), model parameters, minimum data points per model.
> - Withdrawal: yearly target €, "Dividends count toward the target" toggle, valuation scaling multipliers (overpriced ×1.5, on price ×0.75, underpriced ×0).
> - Taxation (Box 3): an editable table of years with deemed return %, tax-free allowance €, rate %.
> Frames: Settings showing the Valuation section; Withdrawal section; Taxation section; a validation error; a "Settings saved" toast.

## Validation checklist (owner)

- [ ] The Dashboard answers "what do I do this month?" within seconds.
- [ ] Record sale is one click from the Dashboard.
- [ ] Labels and the advice notice are visible but not noisy.
- [ ] Settings sections are easy to find, and the valuation settings are understandable without the PRD.

## Out of scope

Backup-age warning (a leftover in the backlog, not in any spec). Phone layouts.

## Design artifact

- Link: https://claude.ai/artifact/ThjQRL6hdgPt9vUi7Jucns
- Approved on: 2026-11-22
