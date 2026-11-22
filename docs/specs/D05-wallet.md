---
id: "D05"
title: Wallet screen
kind: design
depends_on: ["D00", "D02"]
blocks: ["04"]
source_specs: ["04", "06", "07"]
prd_refs: [F10, F12, F13, F33]
---
# D05 — Wallet screen

> Design spec. Designed with Claude as a claude.ai Design artifact on the D00 design system, then validated by the owner. Status lives in docs/BACKLOG.md. The performance section and the Box 3 entry point on this screen are designed in D07; this design leaves their places.

## Screens and content (from spec 04)

- **Holdings table** per symbol:
  - Shares held, average cost, cost basis, current value, unrealized gain € and %, realized gain, dividends received and fees paid.
  - A totals row across all symbols.
  - Each row links to the Symbol screen.
- **Transactions list:**
  - Type (buy, sell, fee, dividend), date, symbol, quantity, price, amount, fees and source (DEGIRO import, IBKR import, manual).
  - Filters by symbol, type, source and date range. Paginated.
  - Edit and delete per row.
- **Add / edit transaction form** (sheet), whose fields change with the type:
  - Buy and sell: date, symbol, quantity, price, fees.
  - Dividend: date, symbol, amount.
  - Fee: date, symbol (optional), amount.
  - The form refuses a sell that would make holdings negative, with a clear error.
- **Delete confirmation.**

## States

Empty wallet (point to Import and Add transaction), filtered with no matches, form validation errors, oversell error, loading.

## Design prompt

> Using the D00 design system and the D02 shell, design the **Wallet** screen of a desktop-only ETF sell-planning app. EUR only, fake data (3–4 funds like "Example S&P 500 UCITS ETF (Acc)", "Example Tech Sector UCITS ETF", "Example Health Care Sector UCITS ETF"). Leave a slot above the tables for a performance chart (designed separately) and a "Box 3 estimate" link in the header.
>
> 1. **Holdings** table: Symbol (name + ISIN), Shares, Avg cost, Cost basis, Value, Unrealized € and %, Realized, Dividends, Fees; a bold totals row; rows link to the Symbol page; data-age badge in the section header.
> 2. **Transactions** table: Date, Type (Buy / Sell / Fee / Dividend as badges), Symbol, Quantity, Price, Amount, Fees, Source (DEGIRO import / IBKR import / Manual); filters (symbol, type, source, date range); pagination; row actions Edit / Delete; a primary "Add transaction" button and an "Import CSV" secondary button.
> 3. **Add / edit transaction** side sheet whose fields change with the type: Buy/Sell (date, symbol, quantity, price, fees, computed amount displayed read-only from the server preview), Dividend (date, symbol, amount), Fee (date, optional symbol, amount). Show the error "You hold 40 shares; you can't sell 55."
> 4. Delete confirmation dialog.
> Frames: filled wallet; Add transaction sheet for Buy; for Dividend; oversell error; empty wallet ("Import your history from DEGIRO or Interactive Brokers, or add a transaction by hand.").

## Validation checklist (owner)

- [ ] Holdings figures match what I'd check against my brokers, at a glance.
- [ ] Adding a transaction by hand is quick, and only the needed fields show.
- [ ] Source is visible, so imported and manual rows can be told apart.

## Design artifact

- Link: https://claude.ai/artifact/AMzexqW5c5urDX2PK4g5Bh
- Approved on: 2026-11-22
