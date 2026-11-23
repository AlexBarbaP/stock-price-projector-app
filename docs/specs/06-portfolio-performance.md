---
id: "06"
title: Portfolio performance
depends_on: ["04", "D07"]
prd_refs: [F14, F13, F36, A4, A10, P2, Q9]
modules: [portfolio, marketdata]
---
# 06 — Portfolio performance

> Grilled on 2026-11-23; see Grill Decisions.

## Problem Statement

The holdings view (spec 04) shows where the wallet stands today. It doesn't show how the wallet got there: whether the money put in has grown, and how the value moved through dips and recoveries since the first purchase. Working that out by hand across two brokers and daily prices is impractical.

## Solution

The Wallet screen gets a performance chart: **portfolio value against net amount invested, one point per day from the first transaction to today** (F14).

- **Portfolio value** on a day = for each symbol, shares held at the end of that day × that day's close, summed. Days without a close (weekends, holidays) carry the last close forward.
- **Net amount invested** on a day = buys minus sell proceeds, counted up to that day. Fees and dividends are shown as defined in the open questions.
- The chart can be zoomed, and there's a table of the same data for accessibility (Q9).
- The series is computed by a read-side query (CQRS-lite, A4), from one price query per symbol and the transaction list, never one query per day.

## User Stories

1. As the owner, I want a chart of portfolio value over time, so that I can see how the wallet has moved since I started.
2. As the owner, I want the net amount invested on the same chart, so that I can see at a glance whether the wallet is worth more than I put in.
3. As the owner, I want the chart to start at my first transaction, so that the whole history is shown.
4. As the owner, I want one point per day, so that dips and recoveries show at their real size.
5. As the owner, I want sales to lower the net amount invested, so that withdrawals don't look like losses.
6. As the owner, I want the chart to update after I record or import a transaction, so that it always matches the wallet.
7. As the owner, I want the latest point to use the most recent price the app has, so that the chart ends where the holdings view does.
8. As the owner, I want to zoom into a date range, so that I can look at a single year or dip.
9. As the owner, I want to hover over a day and see value, net invested and the difference in € and %, so that I can read exact numbers.
10. As the owner, I want a table version of the same data, so that I can read it without the chart (Q9).
11. As the owner, I want the chart to show how old the price data is when the data API has been failing (F9), so that I know the latest point may be stale.
12. As the owner, I want the chart to load in under a second even with years of daily data (F36), so that the Wallet screen stays quick.
13. As the owner, I want an empty state when there are no transactions yet, pointing to manual entry and import, so that I know how to start.

## Implementation Decisions

- **Module.** `portfolio` owns the query. Daily closes come through the published `marketdata` application interface (A6), as one series per symbol for the needed date range.
- **Query, not aggregate (A4).** A `PortfolioPerformance` query reads transactions from a read adapter into result types and asks Market Data for the price series. No aggregate is loaded. The maths (shares held per day, carry-forward of closes, value and net invested per day) is a pure domain function, tested without I/O.
- **Money (A10).** Values and net invested are decimal Money in EUR. Shares × close is computed in decimal. Rounding follows the documented rounding policy from 00a.
- **Query count (P2).** One query for the transactions, one price query per held symbol for the date range. The N+1 detector from 00b covers it.
- **API (under `/api/v1`).** One endpoint returns the daily series (date, portfolio value, net invested) plus the date of the latest price used. The series is a bounded result for a single chart, not a paginated list; its size is capped by the number of days since the first transaction. *(Open question below.)*
- **Screen.** A performance section on the Wallet screen: ECharts line chart with zoom, tooltip and a table alternative. No calculations in the UI (A11).
- **No schema change** expected.

## Testing Decisions

A good test checks the series a known history produces, not the loops that build it.

- **Seam, the performance query (proposed — confirm in grill).** One seam: the query use case with in-memory fakes of the transaction read adapter and the Market Data interface. Hand-worked examples: a single buy held through a weekend (carry-forward), a buy then a partial sale (net invested drops by proceeds), two symbols with different trading calendars, a fee and a dividend (per the agreed definition).
- **Property-based.** For any valid transaction history, net invested on the last day equals buys − sell proceeds (± fees and dividends as agreed), and value is zero on days when no shares are held.
- **Integration.** The read adapter against a real database, with the query-count check.
- **API.** The endpoint through the whole backend, including the session check.
- **Frontend.** A component test that the table alternative shows the same points as the chart's data.

## Acceptance Criteria

- [ ] The Wallet screen shows portfolio value and net amount invested, daily from the first transaction to the latest price.
- [ ] Results for the hand-worked example histories match the expected values exactly.
- [ ] Weekends and holidays carry the last close forward.
- [ ] Recording or importing a transaction changes the series on the next load.
- [ ] The chart can be zoomed, shows exact values on hover, and has a table alternative.
- [ ] The query uses one transaction query and one price query per symbol; the N+1 detector passes.
- [ ] Data age is shown when prices are stale.
- [ ] The endpoint requires a session.

## Out of Scope

- Holdings, average cost and gains per symbol (spec 04).
- Box 3 value on 1 January (spec 07).
- Comparison with the equal-monthly-sales baseline (spec 11).
- Returns measures such as time-weighted or money-weighted return; F14 asks only for value against net invested.

## Open Questions for the Grill

1. **What counts in net amount invested?** *Recommended:* buys (including their fees) minus sell proceeds (after fees). Dividends aren't added or subtracted; they show in value only if reinvested by a buy.
2. **Endpoint size.** Return the whole daily series, or downsample for long ranges? *Recommended:* the whole series (about 7,500 points for 30 years is small); ECharts handles it with canvas rendering.
3. **Should the series be cached?** *Recommended:* no cache at first; add one only if the page misses the 1 s target (F36).

## Grill Decisions

Grilled on 2026-11-23. These override conflicting lines above.

1. **Net amount invested (Q1).** On a day: the sum of buys including their fees (quantity × price + fees) minus the sum of sale proceeds after fees (quantity × price − fees), counted up to and including that day. Dividends are excluded. Fee transactions not tied to a buy or sell (account-level fees) are excluded too (proposed — owner to confirm at plan review).
2. **Endpoint size (Q2).** The whole daily series, with no downsampling.
3. **Cache (Q3).** No cache. Add one only if the page misses the 1 s target (F36).
4. **Range and the last point** (proposed — owner to confirm at plan review). The series runs from the first transaction's date to today (Clock). Each past day uses the last adjusted close on or before it (carry-forward). Today's point uses the latest price from Market Data's latest-price batch, the same price the holdings view uses, so the chart ends where the holdings view does. A held Symbol with no close on or before a day adds nothing to that day's value, and the response lists it under `missing_prices`.
5. **Result shape** (proposed — owner to confirm at plan review). `GET /api/v1/performance` returns, per day: date, portfolio value, net invested, the difference in € and the difference in %. All are computed on the server, so the UI does no maths. The response also carries the latest price date and the data age. Money and the % are rounded to 2 dp at the boundary (ADR 0004). An empty wallet returns an empty series.
6. **Price queries** (proposed — owner to confirm at plan review). One batch close-series read for all held Symbols over the needed range (an IN-list), not one query per Symbol. The N+1 detector fails a query shape repeated more than 3 times, and the owner holds more than three Symbols. Spec 03 publishes it as `adjusted_close_series_batch(symbol_ids, period)`. Transactions are read through spec 04's `cash_flows(period)` read model, in one query.
7. **Adjusted closes** (proposed — owner to confirm at plan review). Values use spec 03's adjusted closes. A split would make the values before it inexact. This is accepted for now, because ETF splits are rare, and is noted in the manual.
8. **Test seams.** (a) The `PortfolioPerformance` query use case with in-memory fakes of the transaction read adapter and Market Data, run on the hand-worked examples: a buy held over a weekend, a buy then a partial sale, two Symbols with different trading calendars, and a buy with fees alongside a fee and a dividend that don't count. (b) The pure domain series function, with the property tests (last-day net invested = buys with fees − proceeds after fees; value zero on days with no shares). (c) The read adapter against a real database, with the N+1 detector. (d) The HTTP API, including the session check. (e) A frontend component test that the table shows the same points as the chart data.
9. **Table alternative.** The table pages the returned series on the client (presentation only, no maths).
10. **Freshness.** The frontend invalidates the performance query after any transaction add, edit or delete and after an import confirm, so the next load shows the change.

## Further Notes

- The portfolio-value tile on the Dashboard comes from spec 04; this spec only adds the history.
