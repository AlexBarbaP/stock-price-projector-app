---
id: "D04"
title: Symbols search and basic Symbol screen
kind: design
depends_on: ["D00", "D02"]
blocks: ["03"]
source_specs: ["03"]
prd_refs: [F5, F6, F7, F8, F9, F33]
---
# D04 — Symbols search and basic Symbol screen

> Design spec. Designed with Claude as a claude.ai Design artifact on the D00 design system, then validated by the owner. Status lives in docs/BACKLOG.md. D08 extends the Symbol screen with valuation; this design is its first stage and must leave room for it.

## Screens and content (from spec 03)

- **Symbols list and search** (an addition to F33, reached from Wallet and Dashboard; to be confirmed in 03's grill):
  - Added symbols with name, ISIN, exchange (name and code), ticker, last price and an "As of" date (spec 14: the design's "As of" column replaces "data age").
  - A search by name, ticker or ISIN. Results show name, ISIN, exchange, ticker and currency.
  - The owner adds the exact listing. Non-EUR results are shown but disabled, with the reason "Only EUR listings can be added". The same ETF on two exchanges shows as two results.
- **Basic Symbol screen:**
  - A header with name, ISIN, exchange, ticker, delayed quote and data-age badge.
  - An ECharts price-history chart from the fund's first trading day, with zoom over decades of daily data.
  - A "backfilling history" state while the history loads in the background.
  - A stale-data warning when the provider failed (F9).

## States

Search empty, searching, no results, non-EUR result disabled, symbol added; Symbol screen backfilling, normal, stale data.

## Design prompt

> Using the D00 design system and the D02 shell, design the **Symbols** list/search page and the **basic Symbol** screen of a desktop-only ETF sell-planning app. Fake data only.
>
> **Symbols**: a table of added symbols (name, ISIN, exchange, ticker, last price, "as of" date). A search box "Search by name, ticker or ISIN". Results list name, ISIN, exchange, ticker and currency, with an "Add" button per listing. The same ETF on two exchanges appears as two rows (e.g. Example S&P 500 UCITS ETF on XETRA EUR and on LSE USD). A non-EUR row is visible but its Add button is disabled with the reason "Only EUR listings can be added". Frames: list with search results; no results; just-added confirmation.
>
> **Symbol** (first stage; valuation is added later on the same page, so leave clear space below the chart for period/window controls, a comparison table and a gauge): a header with fund name, ISIN, exchange, ticker, delayed quote "€98.31 (delayed)" and data-age badge; a large price-history line chart from 2010 to today with a zoom slider and range presets. Frames: normal; "Loading full price history…" backfilling state; stale data ("Market data unavailable — showing prices from 20 Nov") warning. (Spec 14: built as the artifact draws it, a title "Market data unavailable" and a body line "Showing prices from 20 nov. They update when the provider is back.")

## Validation checklist (owner)

- [ ] It's obvious which listing (exchange, currency) I'm adding.
- [ ] The non-EUR reason is clear.
- [ ] Data age is always visible on the Symbol screen.

## Design artifact

- Link: https://claude.ai/artifact/WoTTmX77vSAFoB3T1KS5iJ
- Approved on: 2026-11-22
