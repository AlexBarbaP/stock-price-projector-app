---
id: "10"
title: Withdrawal plan
depends_on: ["04", "08", "D02", "D09"]
prd_refs: [F12, F23, F24, F25, F26, F27, F28, F33, F35, F36, A4, A5, A6, A7, A10]
modules: [withdrawal, portfolio, valuation]
---
# 10 — Withdrawal plan

> Grilled on 2026-11-23; see Grill Decisions.

## Problem Statement

Saving has stopped and withdrawals begin. The owner needs to take money out across several ETFs during the year. Today there is no plan: the easy default, selling a fixed amount every month, ignores whether prices are high or low. And there is no number for a limit sell order linked to how soon the money is needed. Deciding each month's sale means looking at charts and guessing, which takes time and isn't written down.

## Solution

A **Withdrawal plan** that the owner opens once a month:

- The owner sets a **yearly target** in € and whether dividends count toward it (F23).
- The app keeps a **rolling month-by-month plan** for the rest of the calendar year (F24). Each month shows a suggested amount in €, which ETF(s) to sell, how many whole shares, and a limit price: the high target for a 1-month window, from the valuation module (spec 08).
- **Monthly amount** = target still to withdraw ÷ months left, scaled by the portfolio's valuation. It's more when overpriced and less when on price, and nothing comes from ETFs labelled underpriced (F25).
- Sales come from the most overpriced ETF first, by score, until the amount is covered, and holdings never go below zero (F26).
- The target is **soft**: a shortfall is spread over the months left, never forced, and doesn't carry into the next year. The plan shows withdrawn so far, the target and the projected year-end total (F27).
- **Record sale** is a quick action on the Dashboard and the plan. It records a sell transaction in the wallet, and the plan recalculates (F12, F28).

The plan recalculates after every recorded sale and when settings change. The daily trigger comes in spec 12. Every screen that shows the plan carries the advice notice (F35).

## User Stories

1. As the owner, I want to set a yearly withdrawal target in €, so that the app knows how much I aim to take out this calendar year.
2. As the owner, I want to choose whether dividends count toward the target, with "yes" as the default, so that dividends I receive reduce what I need to sell.
3. As the owner, I want to change the yearly target during the year, so that the plan follows changes in my needs.
4. As the owner, I want a month-by-month plan for the rest of the calendar year, so that I can see the whole year at a glance.
5. As the owner, I want each month to show a suggested amount in €, so that I know how much to raise.
6. As the owner, I want each month to name the ETF(s) to sell, so that I don't have to choose myself.
7. As the owner, I want each suggestion in whole shares, so that I can place the order at the broker as shown.
8. As the owner, I want a limit price per suggested sale, equal to the high target for a 1-month window, so that I can place a limit sell order straight away.
9. As the owner, I want the monthly amount to be the target still to withdraw divided by the months left, so that the target is spread evenly by default.
10. As the owner, I want the amount scaled up when the portfolio is overpriced, so that I sell more when prices are high.
11. As the owner, I want the amount scaled down when the portfolio is on price, so that I don't sell much at fair prices.
12. As the owner, I want ETFs labelled underpriced never to be suggested, so that I don't sell cheap.
13. As the owner, I want the scaling to be an editable setting, so that I can tune how aggressive the plan is.
14. As the owner, I want the most overpriced ETF (highest score) sold first, and then the next, so that each sale takes the best opportunity.
15. As the owner, I want the plan never to suggest selling more shares than I hold, so that suggestions are always possible.
16. As the owner, I want a shortfall in one month spread over the months left, so that a weak month doesn't force a sale at a bad price.
17. As the owner, I want a shortfall never to carry over into next year, so that each year starts fresh.
18. As the owner, I want to see what I've withdrawn so far this year, so that I know where I stand.
19. As the owner, I want to see the projected year-end total next to the target, so that I know whether I'm on track.
20. As the owner, I want a "record sale" quick action on the plan, so that recording a sale I placed takes seconds.
21. As the owner, I want the same quick action on the Dashboard, so that I can record a sale without navigating.
22. As the owner, I want the record-sale form prefilled from the month's suggestion (symbol, shares, limit price), so that I only correct what differs.
23. As the owner, I want a recorded sale to appear as a sell transaction in the wallet, so that holdings and gains stay right.
24. As the owner, I want the plan to recalculate right after I record a sale, so that the remaining months reflect it.
25. As the owner, I want the plan to recalculate when I change the target, the dividends toggle, the scaling or the target source, so that settings take effect immediately.
26. As the owner, I want the plan to use the target source from my valuation settings (consensus or default model), so that labels and limit prices match the Symbol screen (F20).
27. As the owner, I want to see past versions of the plan, so that I can tell how the suggestions changed over the year.
28. As the owner, I want sales I recorded by hand in the Wallet to count toward the target too, so that the plan doesn't depend on which screen I used.
29. As the owner, I want dividends received this year counted as withdrawn when the toggle is on, so that the plan doesn't over-sell.
30. As the owner, I want a "This month" tile on the Dashboard, so that I see the current suggestion as soon as I log in.
31. As the owner, I want a yearly-progress tile on the Dashboard (withdrawn vs target, projected year-end), so that I see progress at a glance.
32. As the owner, I want the plan to show why a month suggests nothing (for example, every ETF underpriced), so that an empty month isn't confusing.
33. As the owner, I want the advice notice on the plan and on the Dashboard tiles, so that the estimates aren't mistaken for advice (F35).
34. As the owner, I want the plan page usable in under 1 second, so that a monthly check takes minutes, not more (F36).
35. As the owner, I want a clear empty state when I haven't set a yearly target, so that I know what to do first.
36. As the owner, I want a month already past to show what was actually withdrawn, not a suggestion, so that the plan stays honest.

## Implementation Decisions

- **Bounded context:** `withdrawal` owns the yearly target, the plan, plan history and its settings (target, dividends toggle, scaling). Recorded sales are owned by `portfolio`. The plan reads them; it doesn't store its own copy of the truth.
- **Aggregates:**
  - **Withdrawal year** (one per calendar year): the yearly target in Money (€), the dividends-count flag, and the invariants (target ≥ 0, one per year). Changed by commands.
  - **Plan** (a snapshot per recalculation): months from the current month to December, each with amount (Money), suggested sales (symbol by ID, whole-share quantity, limit price as Money) and the reasons for any skipped ETF. Each recalculation stores a new snapshot, which gives the plan history. One command changes one aggregate (A5).
- **Pure planning function** in `withdrawal.domain`: given the target, withdrawn so far, today's date (from the Clock port), holdings per symbol, per-symbol score/label/1-month high target and the scaling setting, it returns the plan. Rules: F25 amount and scaling, F26 ordering by score with whole shares and no negative holdings, F27 soft target and no carry-over. No I/O (A3). Money is decimal; shares are whole decimals; rounding per the 00a policy (A10).
- **Data from other modules (A6):**
  - `portfolio` published interface: holdings per symbol, sells and dividends this year. Recording a sale calls `portfolio`'s published command to create a sell transaction (F12). `withdrawal` never writes the portfolio schema.
  - `valuation` published interface: per symbol, the target source's score, label and the high target for a 1-month window, with the period suggested for that window (F21).
- **Events (A7):**
  - Consumes `portfolio`'s transaction-recorded / changed / deleted events and `valuation`'s settings-changed event (target source, weights, thresholds) → recalculate.
  - Its own settings changes → recalculate.
  - Publishes `PlanRecalculated` (used by spec 12 for alerts).
  - Handlers are idempotent.
- **Schema:** the `withdrawal` schema holds withdrawal years, plan snapshots and plan months. Migrations are additive. Indexes cover the year and snapshot lookups. No cross-schema access (A8).
- **API (`/api/v1`, problem details, input validated at the adapter):**
  - Get and set the yearly target and dividends flag for a year.
  - Get the current plan, with a summary: withdrawn so far, target, projected year-end.
  - List plan history (cursor-paginated).
  - Get and set the scaling setting.
  - Record a sale: a thin command that delegates to `portfolio` and returns the new plan.
- **Settings:** a Withdrawal section on the Settings screen holds the target, dividends toggle and scaling (F25).
- **Screens:**
  - **Withdrawal plan:** a month table, the progress summary, a record-sale action per suggested sale, a history view and the F35 notice.
  - **Dashboard:** "This month's plan" and "Yearly progress" tiles, plus the record-sale quick action.
- **Complexity:** complex (plan maths). The implementer runs on Opus (W12).

## Testing Decisions

- Good tests check external behaviour through public interfaces. Expected plan values come from hand-worked examples in the spec's grill notes, never from re-running the algorithm.
- **Seam 1 (proposed — confirm in grill):** the pure planning function. Unit tests with worked examples:
  - even spread at "on price";
  - more when overpriced;
  - underpriced ETFs skipped;
  - ordering by score;
  - whole shares with a remainder;
  - holdings exhausted, moving to the next ETF;
  - shortfall spread over the months left;
  - December with a shortfall, and no carry-over on 1 January;
  - dividends toggle on and off.
- **Seam 2 (proposed — confirm in grill):** the withdrawal API with a real database and fake `portfolio` / `valuation` published interfaces in unit tests. The full stack runs in API tests: record sale → sell transaction exists in portfolio → plan recalculated.
- **Property-based (Hypothesis):** never sells more shares than held. Quantities are whole and ≥ 0. Sum of suggested amounts ≤ target still to withdraw. No suggestion for an underpriced ETF. Order follows score descending. The plan never covers a month after December.
- **Integration:** repository round-trip for withdrawal years and plan snapshots. Event handler idempotency (the same event twice gives one recalculation result).
- **E2E (journey 3, Architecture PRD):** open the monthly plan, record a sale, see the plan update. One file, run serially.
- **N+1:** the plan query loads holdings and valuations in bulk, one call per module, not per symbol. The detector covers it.

## Acceptance Criteria

- [ ] The owner can set a yearly target in € and a dividends-count flag (default yes) per calendar year.
- [ ] The plan lists every month from the current one to December with amount, ETF(s), whole shares and a limit price equal to the 1-month high target from the target source.
- [ ] Monthly amount = target still to withdraw ÷ months left, scaled by valuation per the scaling setting. Underpriced ETFs are never suggested.
- [ ] Within a month, ETFs are taken in descending score order and no holding goes below zero.
- [ ] A shortfall is spread over the months left and doesn't carry into the next year.
- [ ] The plan shows withdrawn so far, target and projected year-end total.
- [ ] Record sale is available on the plan and the Dashboard, creates a sell transaction in the wallet, and the plan recalculates.
- [ ] The plan recalculates after any recorded, edited or deleted transaction and after any relevant settings change.
- [ ] Plan history lists past snapshots.
- [ ] The Dashboard shows "This month's plan" and "Yearly progress" tiles.
- [ ] The F35 notice is shown on the plan and on the Dashboard's "This month's plan" tile. (Spec 14: only that tile, as the D02 design shows; it was "the Dashboard tiles".)
- [ ] Property tests and e2e journey 3 pass. `openapi.json` and the client are updated. The user manual covers the plan.

## Out of Scope

- Recalculating the plan after the daily price update, and the "new plan month" and "limit price reached" notifications: spec 12.
- Baseline comparison (F29) and longevity projection (F30): spec 11.
- Placing orders at the broker: never (Non-goals).
- Tax per sale and lot selection: never (Non-goals). Cost is the average cost.

## Open Questions for the Grill

1. **Default valuation scaling (F25, open question in the Functionality PRD).** *Recommendation:* a multiplier on the base monthly amount by portfolio label:
   - **overpriced:** × 1.5;
   - **on price:** × 0.75;
   - **underpriced:** × 0 (no sale).

   "Portfolio label" means the holdings-value-weighted score of the ETFs held, mapped through the F19 thresholds. All three multipliers are editable. An alternative is a linear multiplier on the score, 1 + score/100, floored at 0.
2. **Is "portfolio valuation" the weighted score of all holdings, or per ETF?** *Recommendation:* scale the month's amount by the weighted portfolio score; choose ETFs within the month by their own score and label.
3. **Limit price rounding.** *Recommendation:* round the limit price down to 2 decimals (cent). Shares are rounded down to whole, and any remainder moves to the next ETF.
4. **Can a recorded sale exceed the month's suggestion?** *Recommendation:* yes, and the surplus reduces later months' amounts.
5. **Plan history retention.** *Recommendation:* keep every snapshot, which is small. List the latest first.
6. **Proceeds or gross amount toward the target?** *Recommendation:* net proceeds after fees count as withdrawn.

## Grill Decisions

Grilled on 2026-11-23. These override conflicting lines above.

1. **Scaling (Q1).** A multiplier on the month's base amount by **portfolio label**: overpriced ×1.5, on price ×0.75, underpriced ×0, all three editable (Settings, Withdrawal section). The portfolio label is the **holdings-value-weighted score** of the held ETFs that have a score (weight = shares × latest price), mapped through the F19 thresholds from `valuation` (above +33 overpriced, below −33 underpriced; exactly ±33 is on price). Multipliers are decimals from 0 to 3 with at most 2 decimals (proposed — owner to confirm at plan review). The linear alternative is dropped.
2. **Portfolio vs ETF (Q2).** The weighted portfolio score scales the month's amount; within a month each ETF is chosen by its own score and label: highest score first, underpriced never. Equal scores: higher holding value first, then SymbolId (proposed — owner to confirm at plan review). An ETF with no score, no 1-month high target or no whole share left is skipped with a reason (`no-valuation`, `no-limit-price`, `no-shares`); an underpriced one with `underpriced`. If no held ETF has a score, every month suggests nothing with reason `no-valuation` (proposed — owner to confirm at plan review).
3. **Rounding (Q3).** The limit price is the 1-month high target rounded **down** to the cent. Shares are rounded down to whole shares (fractional holdings count only their whole shares), and the euro remainder moves to the next ETF. What no ETF can cover is the month's shortfall.
4. **Sale above the suggestion (Q4).** Allowed. Everything withdrawn counts, so a surplus reduces the later months' amounts.
5. **History (Q5).** Every snapshot is kept and listed latest first. A recalculation whose inputs fingerprint (target, flag, scaling, withdrawals, holdings, valuations, plan month) equals the latest snapshot's stores no new snapshot, so a redelivered event or the record-sale request plus its own `TransactionRecorded` gives one snapshot (proposed — owner to confirm at plan review). Each snapshot records its trigger (`sale-recorded`, `transactions-changed`, `target-changed`, `scaling-changed`, `valuation-settings-changed`; spec 12 adds `prices-updated`) for the history timeline.
6. **Net proceeds (Q6).** A sale counts as withdrawn at its **net proceeds** (quantity × price − fees): the sell's `net_amount` from `PortfolioApi.cash_flows` (spec 04). Planned future sales count at shares × limit price (no fee estimate).
7. **Dividends.** The toggle exists (F23, default yes). When on, dividends received in the year count as withdrawn in their month. The owner's ETFs pay none today.
8. **Planning rule (exact).** Dates are local (Europe/Amsterdam) from the Clock port. For the current month `m` (1–12), `n = 13 − m` months are left, including the current one.
   - `W_before` = withdrawn in months before `m`; `W_now` = withdrawn so far in month `m`; `R = max(0, target − W_before)`.
   - For each month from `m` to December: `amount = round_money(min(R × multiplier ÷ n, R))` (multiply before dividing; half-even to the cent). For the current month the amount still to sell is `max(0, amount − W_now)`; for a later month it is `amount`.
   - That amount is split over the eligible ETFs as in decisions 2 and 3; later months use today's labels, scores and limit prices and the holdings left after the earlier months' planned shares.
   - Next month: `R = max(0, R − (W_now if current month) − planned proceeds of this month)`, `n = n − 1`. So any shortfall is spread over the months left and a surplus shrinks them.
   - December is the last month: what is not covered is not carried; 1 January starts a new Withdrawal year from zero.
   - **Projected year-end total** = withdrawn so far + planned proceeds of the remaining months. Past months show what was actually withdrawn, never a suggestion.
9. **Worked examples (seam 1; expected values by hand).** Common setup unless stated: thresholds ±33; scaling ×1.5 / ×0.75 / ×0; target €12,000; today 2026-10-15 (Oct–Dec, `n = 3`); withdrawn €9,000 before October (`R = €3,000`), nothing in October; one ETF **A**, 1,000 shares, latest price €50, 1-month high target €50.00.

   | # | Case | Inputs that differ | October | November | December | Projected year-end |
   | --- | --- | --- | --- | --- | --- | --- |
   | E1 | Even spread at on price | A score 0; on-price multiplier edited to ×1 | €1,000 → 20 A | €1,000 → 20 A | €1,000 → 20 A | €12,000 |
   | E2 | On price, whole shares with remainder | A score 0 (×0.75) | €750.00 → 15 A (€750) | `R` 2,250: €843.75 → 16 A (€800; €43.75 short) | `R` 1,450: €1,087.50 → 21 A (€1,050) | €11,600 |
   | E3 | Overpriced | A score +60 (×1.5) | €1,500 → 30 A | `R` 1,500: €1,125 → 22 A (€1,100) | `R` 400: min(600, 400) = €400 → 8 A | €12,000 |
   | E6 | Portfolio underpriced | A score −40 (×0) | €0, "Nothing to sell this month" (`portfolio-underpriced`) | €0 | €0 | €9,000 |
   | E7 | Sale above the suggestion | A score +60; €2,000 already withdrawn in October | amount €1,500, still to sell €0 (recorded €2,000) | `R` 1,000: €750 → 15 A | `R` 250: min(375, 250) = €250 → 5 A | €12,000 |
   | E8a | Dividends on | A score +60; Jan–Sep sales €8,000 net, dividends €1,000; toggle on | as E3 | as E3 | as E3 | €12,000 |
   | E8b | Dividends off | as E8a, toggle off (`R` = €4,000) | 4,000 × 1.5 ÷ 3 = €2,000 → 40 A | `R` 2,000: €1,500 → 30 A | `R` 500: €500 → 10 A | €12,000 |

   - **E4 — ordering, holdings exhausted, limit rounding, underpriced skipped, December.** Today 2026-12-10 (`n = 1`), target €12,000, withdrawn €11,000 (`R = €1,000`). Holdings: A 10 shares at €60, score +60, high target €61.237; B 100 shares at €40, score +40, high target €41.999; C 10 shares at €40, score −50. Weighted score (600·60 + 4,000·40 + 400·(−50)) ÷ 5,000 = 35.2 → overpriced, ×1.5: min(1,500, 1,000) = €1,000. A first: limit €61.23, 10 shares (all held) = €612.30, €387.70 left. B: limit €41.99, ⌊387.70 ÷ 41.99⌋ = 9 shares = €377.91, €9.79 left. C skipped (`underpriced`). December plans €990.21; projected year-end €11,990.21; the €9.79 shortfall is not carried.
   - **E5 — December shortfall and 1 January.** Today 2026-12-10, withdrawn €10,000 before December (`R = €2,000`), A score 0 (×0.75): €1,500 → 30 A. Projected year-end €11,500; €500 short. On 2027-01-04 with a 2027 target of €12,000 and nothing withdrawn: January = 12,000 × 0.75 ÷ 12 = €750 → 15 A. The €500 is not added.
10. **Test seams.** Seam 1: the pure planning function `plan_withdrawals` in `withdrawal.domain` (examples E1–E8 above plus the Hypothesis properties in Testing Decisions). Seam 2: the `withdrawal` HTTP API against a real database with fake `portfolio` and `valuation` published interfaces (`PortfolioApi`, `ValuationApi` fakes injected at the composition root). Seam 3: the full-stack API test and e2e journey 3 (record sale → sell transaction in portfolio → plan recalculated). Event handlers are tested by publishing the event twice and asserting one snapshot.
11. **Year without a target.** No automatic copy: the plan for a year without a Withdrawal year shows the empty state ("Set a yearly withdrawal target"). The year resource returns the previous year's target as `previous_target` so the Settings form can prefill it (proposed — owner to confirm at plan review).
12. **Withdrawal settings aggregate.** The scaling multipliers are one `WithdrawalSettings` aggregate (single row), separate from the per-year Withdrawal year (target, dividends flag), so each command changes one aggregate.
13. **Record sale.** `POST /api/v1/withdrawal/sales` calls `portfolio`'s published `PortfolioApi.record_sell`, then recalculates and returns the new plan. Oversell is `portfolio`'s 422 problem, passed through. The sheet reuses spec 04's `TransactionFormSheet` (`lockedType` sell, `initialValues` from the suggestion).
14. **Events.** `withdrawal` consumes `TransactionRecorded`, `TransactionEdited`, `TransactionDeleted` (04), `TransactionsImported` (05, if published) and `ValuationSettingsChanged` (08); it publishes `PlanRecalculated` with the snapshot ID, year, plan month (`YYYY-MM`) and the current month's suggested sales (symbol, shares, limit price), so spec 12 can check the limit price without a query. `PlanMonthStarted`, `LimitPriceReached` and the daily trigger belong to spec 12 (its Grill Decisions 12 and 13), built on this spec's snapshots (decided while slicing).
15. **Empty plan state in the API.** `GET /api/v1/withdrawal/plan` returns 200 with `status: "no-target"` and no months when the year has no target, not an error (decided while slicing).

## Further Notes

- The 1-month limit price uses the analysis period suggested for a 1-month window (default 1Y, F21), not the period the owner last chose on the Symbol screen.
- If the target source is a single model with no value for the 1-month window, the valuation interface falls back to the consensus (Models section). The plan just uses what it gets.
