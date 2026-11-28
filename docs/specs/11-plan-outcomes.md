---
id: "11"
title: "Plan outcomes: baseline and longevity"
depends_on: ["10", "D09"]
prd_refs: [F29, F30, F35, F36, P1, A3, A6, A10]
modules: [withdrawal, portfolio, marketdata, valuation]
---
# 11 — Plan outcomes: baseline and longevity

> Grilled on 2026-11-23; see Grill Decisions.

## Problem Statement

The plan from spec 10 tells the owner what to sell, but not whether the approach works. The main success measure in the Functionality PRD is a higher average sale price than selling the same total in equal monthly amounts. Without that comparison, the owner can't tell whether selling into overpriced months beats the easy default. The owner also doesn't know how long the portfolio will last at the current yearly target, which is the question behind every withdrawal.

## Solution

Two outcome views on the Withdrawal plan screen:

- **Baseline comparison (F29).** For each year with sales, it compares the owner's actual average sale price and proceeds with a baseline: selling the same total in equal monthly amounts at each month's first trading-day close.
- **Longevity projection (F30).** At the yearly target, it projects how many years the portfolio is expected to last, as a median and a pessimistic case. It uses a seeded Monte Carlo over the Max period of each held ETF's price history.

Both are estimates and carry the advice notice (F35). The longevity simulation is added to the projection timing test (P1).

## User Stories

1. As the owner, I want to see, for each year, my actual average sale price compared with the equal-monthly baseline, so that I know whether my timing beat the easy default.
2. As the owner, I want to see my actual proceeds compared with the baseline's proceeds for the same total, so that I see the difference in euros.
3. As the owner, I want the baseline to sell the same total in equal monthly amounts at each month's first trading-day close, so that the comparison is fair and well defined.
4. As the owner, I want the comparison per year, so that I can track it year over year as the success measure asks.
5. As the owner, I want the current year's comparison to cover the months so far, so that I can see how this year is going.
6. As the owner, I want the comparison to use my real recorded sales, including ones entered in the Wallet or imported, so that it reflects what I actually did.
7. As the owner, I want the baseline to sell from the same ETFs in the same proportions as I sold, so that differences come from timing, not from choosing other funds.
8. As the owner, I want a clear "no sales yet" state for years without sales, so that empty years aren't confusing.
9. As the owner, I want to see how many years my portfolio is projected to last at my yearly target, so that I know whether the target is sustainable.
10. As the owner, I want a median and a pessimistic case, so that I see both the likely and the bad outcome.
11. As the owner, I want the longevity projection to use the full price history (Max period), so that it reflects the long-term trend and its dips.
12. As the owner, I want the projection to update when I change the yearly target, so that I can try different targets.
13. As the owner, I want the projection to update when my holdings change, so that it reflects the current portfolio.
14. As the owner, I want the projection to be repeatable for the same inputs, so that the number doesn't jump on every reload.
15. As the owner, I want to see the assumptions behind the projection (paths, period, percentile for the pessimistic case), so that I understand what it means.
16. As the owner, I want the projected lifetime shown and kept year over year, so that I can track it as the success measure asks.
17. As the owner, I want the advice notice next to both views, so that estimates aren't mistaken for promises (F35).
18. As the owner, I want both views to load in under 1 second, so that the plan page stays fast (F36).
19. As the owner, I want the projection to show "lasts beyond N years" when the portfolio doesn't run out within the horizon, so that a sustainable target is shown clearly.
20. As the owner, I want the baseline to account for dividends only when dividends count toward the target, so that the totals match the plan's definition of withdrawn.

## Implementation Decisions

- **Module:** `withdrawal` owns both outcome views. It reads data through published interfaces (A6):
  - `portfolio`: sells per year, holdings, dividends;
  - `marketdata`: daily closes, first trading day of each month;
  - `valuation`: the GBM simulation primitive, reused rather than duplicated.
- **Pure functions in `withdrawal.domain` (A3):**
  - **Baseline:** inputs are the actual sales in a year, as (date, symbol, quantity, proceeds), plus the month's first trading-day closes. The output is actual average price and proceeds against baseline average price and proceeds, per symbol and in total.
  - **Longevity:** inputs are current holdings value per symbol, the yearly target, the drift and volatility estimated from the Max period of each symbol's log returns, a seeded random generator (Clock and seed passed in) and the path count. Each simulated year withdraws the target until value reaches zero. The output is the median and pessimistic years to depletion, capped at a horizon.
- **Simulation:** reuse `valuation`'s GBM through its published application interface, or a shared domain function exposed by it, rather than a second copy. Multi-symbol paths use per-symbol parameters. Correlation handling is an open question.
- **Numbers:** Money is decimal (A10). Simulation maths uses floats internally and converts at the boundary under the 00a rounding policy.
- **Persistence:** a small additive table in the `withdrawal` schema stores a yearly snapshot of the projected lifetime, for the year-over-year tracking in the success measures. Baseline figures are computed on read.
- **API (`/api/v1`):**
  - Baseline comparison per year (a list, cursor-paginated).
  - Longevity projection for the current target, or for an optional what-if target passed as a query parameter.
- **UI:** a baseline panel (table per year, plus a chart with a table alternative, Q9) and a longevity panel on the Withdrawal plan screen, each with the F35 notice. No calculation in the UI (A11).
- **Cache:** longevity results are cached, keyed on (holdings fingerprint, target, parameters, price history stamp: first day, last day and row count per Symbol, from marketdata's `price_history_stamps`; the cache is owned by the app) (changed in cleanup task 11-07).

## Testing Decisions

- Good tests check external behaviour. Expected values come from hand-worked examples, never from re-running the code's formulas.
- **Seam 1 (proposed — confirm in grill):** the pure baseline function. Worked examples: three sales in one year at known prices against known first-trading-day closes, with expected averages computed by hand. A year with no sales. Sales in only some months.
- **Seam 2 (proposed — confirm in grill):** the pure longevity function with a fixed seed. Worked example with zero volatility, where depletion years can be computed exactly (for example, €100k at 0% drift with a €10k target gives 10 years). Then sanity checks with volatility.
- **Property-based (Hypothesis):**
  - the euros sold in the baseline equal the actual euros sold that year (each month sells the same euro amount at that month's first trading-day close), exactly (aligned by spec 13);
  - pessimistic ≤ median;
  - a higher target never lengthens the median lifetime;
  - zero holdings give 0 years;
  - results are deterministic for a fixed seed.
- **API tests:** both endpoints return problem details on invalid input and require a session.
- **Performance:** the projection timing test (P1) is extended so that the timed live projection includes the longevity Monte Carlo on the 30-year fake series, and it still finishes in under 1 s.

## Acceptance Criteria

- [ ] For each year with sales, the plan screen shows the actual average sale price and proceeds against the equal-monthly baseline at each month's first trading-day close.
- [ ] The current year shows months so far. Years without sales show an empty state.
- [ ] Longevity shows median and pessimistic years at the yearly target, from a seeded Monte Carlo over the Max period.
- [ ] Changing the yearly target or the holdings updates longevity. A what-if target can be tried without saving.
- [ ] The yearly projected lifetime is stored for year-over-year tracking.
- [ ] Both panels carry the F35 notice and have a table alternative for charts.
- [ ] The projection timing test includes longevity and passes in under 1 s.
- [ ] `openapi.json` and the client are updated. The user manual explains both views.

## Out of Scope

- The plan itself and record sale: spec 10.
- Model accuracy (F22): spec 09.
- Inflation adjustment or changing targets over time in the longevity model: not in the PRDs.

## Open Questions for the Grill

1. **Year-end summary screen beyond F29 (open question in the Functionality PRD)?** *Recommendation:* no separate screen. The baseline table per year plus the stored yearly lifetime snapshot are the year-end summary. Revisit after the first year.
2. **Baseline symbol mix.** *Recommendation:* the baseline sells each symbol in the same euro proportions as the owner's actual sales that year.
3. **Pessimistic case percentile.** *Recommendation:* 10th percentile of years to depletion, matching the Monte Carlo model's low target.
4. **Path count and horizon.** *Recommendation:* 10,000 paths and a 50-year horizon. Show "50+ years" when not depleted.
5. **Correlation between ETFs.** Most track the S&P 500 or a sector of it, so they move together. *Recommendation:* simulate on the portfolio's combined daily value series (holdings-weighted) over the common history, rather than independent per-symbol paths, which would understate risk.
6. **Withdrawal timing within a simulated year.** *Recommendation:* monthly withdrawals of target ÷ 12.

## Grill Decisions

Grilled on 2026-11-23. These override conflicting lines above.

1. **No year-end screen (Q1).** The baseline table per year plus the stored yearly lifetime snapshot are the year-end summary. Revisit after the first year.
2. **Baseline symbol mix (Q2).** The baseline sells each symbol in the same euro proportions as the owner's actual sales that year: symbol `s` gets its own actual total `T_s`.
3. **Pessimistic case (Q3).** The 10th percentile of years lasted.
4. **Paths and horizon (Q4).** 10,000 paths, a 50-year (600-month) horizon; a result beyond it shows "50+ years".
5. **Correlation (Q5).** Longevity simulates **one GBM on the combined portfolio**: the daily value series Σ (current shares × adjusted close) over the common history of the held symbols (from the latest first close among them), not per-ETF paths. Drift and volatility come from that series' daily log returns. The per-symbol wording in Implementation Decisions is replaced.
6. **Withdrawal timing (Q6).** Monthly withdrawals of target ÷ 12. Each simulated month grows first, then withdraws. A withdrawal is paid only if the value before it is at least the withdrawal (exact, no tolerance). The result per path is the months paid in full, capped at the horizon, with `beyond_horizon` when months equals the horizon; years lasted = months paid ÷ 12, shown to 1 decimal (half-even) (aligned at close with ADR 0045; decision recorded during task 11-03).
7. **GBM reuse.** `withdrawal` calls `valuation`'s published seeded GBM primitive (`ValuationApi.simulate_gbm`, see the plan's Contracts section) with the combined series, start value, monthly withdrawal, path count, horizon and seed. It never imports `valuation.domain`. The seed is derived from (holdings fingerprint, target, paths, horizon, last price date): the first 8 bytes of a SHA-256, so the same inputs give the same result (proposed — owner to confirm at plan review).
8. **Percentiles.** Nearest rank on the per-path months paid, sorted ascending, a non-depleted path counting as beyond the horizon: the p-th percentile is element ⌈p × N⌉ − 1 (0-based). Example: 10 paths paying 12, 24, …, 120 months → pessimistic 12 months = 1.0 year, median element 4 = 60 months = 5.0 years.
9. **Baseline definition (decided while slicing).** "Same total" means the same euros. For each symbol, the baseline sells `T_s ÷ M` euros in each month of the comparison range at that month's first trading-day close, so it would have sold Σ (`T_s ÷ M` ÷ close) shares; its **average price** is `T_s` ÷ those shares. **Baseline proceeds** = the owner's actual shares × the baseline average price (what the owner's shares would have fetched under the baseline), so the difference is in euros. Actual proceeds and average price are gross (quantity × price, fees excluded on both sides) (proposed — owner to confirm at plan review). The total row sums proceeds; average prices are per symbol only.
10. **Comparison range.** From the year's first month with a sale to December; for the current year, to the current month (proposed — owner to confirm at plan review). A month with no stored close for a symbol is excluded for that symbol (its `T_s` spread over its other months) and flagged.
11. **Dividends (story 20).** Dividends never enter the baseline: it compares sale prices only (proposed — owner to confirm at plan review).
12. **Worked examples (seam 1, baseline).** Year 2025, range October–December (`M = 3`).
    - Symbol A: sales 10 Oct 10 @ €105 (€1,050), 4 Nov 6 @ €175 (€1,050), 2 Dec 8 @ €112.50 (€900): `T_A` = €3,000, 24 shares, actual average €125.00. First trading-day closes: Oct €100, Nov €200, Dec €100. Baseline sells €1,000 a month: 10 + 5 + 10 = 25 shares, average €120.00. Baseline proceeds 24 × 120 = €2,880; difference +€120.00 (+4.17%).
    - Symbol B: one sale 5 Nov 12 @ €100: `T_B` = €1,200, actual average €100.00. Closes Oct €100, Nov €100, Dec €50. Baseline €400 a month: 4 + 4 + 8 = 16 shares, average €75.00. Baseline proceeds 12 × 75 = €900; difference +€300.00 (+33.33%).
    - Total: actual €4,200 against baseline €3,780, +€420.00 (+11.11%).
    - A year with no sales: no row (the API omits it; the UI shows "no sales yet" when the list is empty or the current year has none). The December close of B missing: B's €1,200 spread over Oct–Nov (€600 each: 6 + 6 = 12 shares, average €100.00, difference €0.00) and December flagged for B.
13. **Worked examples (seam 2, longevity, zero volatility via a flat combined series).**
    - €100,000, target €10,000 (€833.33/month) → 120 withdrawals → median = pessimistic = 10.0 years.
    - €100,000, target €12,000 (€1,000/month) → 100 withdrawals → 8.3 years.
    - €100,000, target €1,000 → not depleted in 600 months → "50+ years". Target €0 → "50+ years".
    - No holdings → 0 years.
    - Combined series: A 10 shares with closes d1 €100, d2 €110, d3 €121; B 5 shares with closes from d2: €200, €220 → common history d2–d3, values €2,100 and €2,310.
14. **Test seams.** Seam 1: the pure baseline function in `withdrawal.domain` (examples above, properties). Seam 2: the pure longevity functions in `withdrawal.domain` (combined series, seed, percentiles, years lasted) plus the `ProjectLongevity` use case with fake `portfolio` and `marketdata` interfaces and the **real** in-process `ValuationApi.simulate_gbm` (the examples above). Seam 3: the HTTP API against a real database. The P1 timing test includes the longevity projection (10,000 paths, 600 months) on the 30-year fake series.
15. **Cache and snapshot (decided while slicing).** The longevity result is cached in process (LRU) keyed on (holdings fingerprint, target, paths, horizon, price history stamp: first day, last day and row count per Symbol, from marketdata's `price_history_stamps`; the cache is owned by the app) (changed in cleanup task 11-07); no cache table. The yearly lifetime snapshot is a `LifetimeSnapshot` aggregate per year in the `withdrawal` schema, refreshed by `withdrawal`'s own handler on `PlanRecalculated` at the saved target (latest value of the year wins). A what-if target is never stored (proposed — owner to confirm at plan review).

## Further Notes

- The "first trading-day close" comes from stored `marketdata` price history. A month with no stored price for a symbol is excluded and flagged.
- Reusing the GBM code from `valuation` keeps one tested implementation, as in the Architecture PRD's single-source rule for business logic.
