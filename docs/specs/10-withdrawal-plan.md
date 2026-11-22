---
id: "10"
title: Withdrawal plan
depends_on: ["04", "08", "D02", "D09"]
prd_refs: [F12, F23, F24, F25, F26, F27, F28, F33, F35, F36, A4, A5, A6, A7, A10]
modules: [withdrawal, portfolio, valuation]
---
# 10 — Withdrawal plan

> Draft synthesised from the PRDs. Not grilled yet (W2). Status and readiness live in docs/BACKLOG.md.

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
- [ ] The F35 notice is shown on the plan and on the Dashboard tiles.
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

## Further Notes

- The 1-month limit price uses the analysis period suggested for a 1-month window (default 1Y, F21), not the period the owner last chose on the Symbol screen.
- If the target source is a single model with no value for the 1-month window, the valuation interface falls back to the consensus (Models section). The plan just uses what it gets.
