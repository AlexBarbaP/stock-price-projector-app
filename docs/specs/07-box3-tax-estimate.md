---
id: "07"
title: Box 3 tax estimate
depends_on: ["04", "D02", "D07"]
prd_refs: [F15, F35, A6, A7, A8, A10]
modules: [taxation, portfolio, marketdata]
---
# 07 — Box 3 tax estimate

> Grilled on 2026-11-23; see Grill Decisions.

## Problem Statement

Every year the owner has to work out the Dutch Box 3 base: the portfolio's value on 1 January. That means summing holdings across two brokers and finding each fund's price on the first trading day, then applying that year's deemed return, tax-free allowance and rate. The rules and rates change often, and a reform toward taxing actual returns is planned, so any built-in formula has to be easy to change.

## Solution

A new **Taxation** module gives a yearly Box 3 estimate (F15):

- The owner picks a year. The app shows the portfolio value on 1 January of that year (holdings at the start of 1 January × the last close on or before that date), and per-symbol detail.
- That year's **deemed return, tax-free allowance and rate** are editable settings, one set per year.
- The app shows the estimated tax and marks it clearly as an estimate.
- Taxation doesn't read Portfolio's data. It subscribes to Portfolio's domain events and keeps its own projection of holdings over time (architecture PRD risk table). Prices come through the Market Data interface.

## User Stories

1. As the owner, I want to pick a year and see my portfolio value on 1 January of that year, so that I know my Box 3 base without adding it up by hand.
2. As the owner, I want the per-symbol breakdown of that value (shares, price used, value), so that I can check it against the broker statements.
3. As the owner, I want the price used for each symbol to be the last close on or before 1 January, so that holidays don't leave gaps.
4. As the owner, I want to set the deemed return for each year, so that the estimate uses that year's rule.
5. As the owner, I want to set the tax-free allowance for each year, so that the estimate subtracts the right amount.
6. As the owner, I want to set the tax rate for each year, so that the estimated tax is right.
7. As the owner, I want to see the calculation step by step (value, minus allowance, times deemed return, times rate), so that I understand where the number comes from.
8. As the owner, I want the estimated tax shown in €, so that I can set money aside for it.
9. As the owner, I want the result clearly marked as an estimate, so that I don't mistake it for an official assessment.
10. As the owner, I want a year with no rates set to tell me so, instead of using another year's values silently, so that I never get an estimate based on the wrong rules.
11. As the owner, I want the estimate to update when I record, edit, delete or import a transaction dated before that 1 January, so that it stays consistent with my history.
12. As the owner, I want a value of zero when I held nothing on 1 January, so that years before my first purchase are clear.
13. As the owner, I want the estimate available for every year since my first transaction, so that I can check past years too.
14. As the owner, I want the formula kept in one place, so that a change in the Box 3 rules is a small, separate change.

## Implementation Decisions

- **Module `taxation`** (bounded context from the architecture PRD), with its own domain, application and adapters, its own schema and migrations (A8).
- **Holdings projection.** Taxation subscribes to Portfolio's transaction events (recorded, changed, deleted, imported) through the outbox and in-process dispatcher from spec 02 (A7). Handlers are idempotent and keep a per-symbol, per-day shares-held projection in the `taxation` schema. No reads of the `portfolio` schema (A8).
- **Prices.** The close on or before 1 January comes through the published `marketdata` application interface (A6).
- **Domain.** A pure `Box3Estimate` calculation: (value on 1 January − allowance, floored at zero) × deemed return × rate. All decimal Money and decimal rates (A10), with rounding under the rounding policy from 00a. The formula sits behind one domain function so a rule change replaces it in one place.
- **Settings owned.** A `Box3Rates` aggregate per year (deemed return, allowance, rate). Invariants: rates between 0 and 1, allowance ≥ 0. Edited in a Taxation section of the Settings screen from spec 01.
- **API (under `/api/v1`).** Read the estimate for a year (value, per-symbol breakdown, rates used, tax, data age); list and update rates per year.
- **Screen.** A Box 3 view, reached from the Wallet screen, with a year picker, breakdown, calculation steps and the estimate marking. No calculations in the UI (A11).
- **Events.** No events published. Consumed: Portfolio's transaction events.

## Testing Decisions

A good test checks the estimate a known history and known rates produce.

- **Seam, the estimate query (proposed — confirm in grill).** The Box 3 query use case with fakes of the holdings projection and the Market Data interface. Expected values are worked by hand from published examples of the Box 3 formula for a past year.
- **Seam, the event handlers (proposed — confirm in grill).** Feeding Portfolio events into Taxation's handlers produces the expected shares held on 1 January, including replaying the same event twice (idempotency).
- **Property-based.** The Box 3 base equals the sum over symbols of Portfolio's holdings on 1 January × the price used (the architecture PRD's "Box 3 base consistent with holdings"). The tax is never negative.
- **Integration.** Taxation's repositories and projection against a real database.
- **API.** Estimate and rates endpoints through the whole backend, including the session check.

## Acceptance Criteria

- [ ] For a chosen year, the app shows the value on 1 January, per-symbol breakdown, the rates used and the estimated tax, marked as an estimate.
- [ ] The price used is the last close on or before 1 January.
- [ ] Deemed return, allowance and rate can be edited per year; invalid values are refused.
- [ ] A year without rates says so and shows no tax.
- [ ] The estimate changes after a transaction dated before that 1 January is recorded, edited, deleted or imported.
- [ ] Taxation reads no other module's schema; the architecture tests pass.
- [ ] Results for the hand-worked examples match exactly; the property test linking the base to holdings passes.
- [ ] Every endpoint requires a session.

## Out of Scope

- Tax per sale and lot selection (functionality PRD non-goal).
- Filing or exporting a tax return.
- Other Box 3 assets (savings, debts, partner allocation). The estimate covers this portfolio only.
- A new Box 3 formula for the planned reform; that is a separate change when the rules are known.

## Open Questions for the Grill

1. **Which years and rates to seed?** *Recommended:* seed rates for every year from the first transaction to the current year from the Belastingdienst's published figures, entered by the owner during the grill. Nothing is seeded from memory by an agent.
2. **Deemed return for which asset class?** Box 3 uses different deemed returns per asset class. *Recommended:* one deemed return per year for "other assets" (investments), since the portfolio is all ETFs.
3. **Allowance for one person or a fiscal partner?** *Recommended:* one editable allowance per year; the owner enters the share that applies.
4. **The planned reform toward actual returns.** *Recommended:* no work now. The formula sits behind one domain function, and the reform is a separate spec when its rules are final.

## Grill Decisions

Grilled on 2026-11-23. These override conflicting lines above, including "partner allocation" under Out of Scope and the seeding input in docs/BACKLOG.md.

1. **No seeded rates (Q1).** Nothing is seeded. The owner enters each year's figures in the Taxation section of Settings. A year without rates shows "No Box 3 rates for <year> yet". It still shows the value on 1 January and its breakdown, but no tax.
2. **Deemed return (Q2).** One deemed return per year, for "other assets" (investments).
3. **Fiscal partner (Q3): modelled** (proposed — owner to confirm at plan review). Each year's settings hold the deemed return, the tax-free allowance **per person**, the rate, **fiscal partner** (yes/no) and the **owner's allocation** of the Box 3 base. The allocation is 0–100 %; it must be 100 % without a partner and defaults to 50 % when a partner is set. The rule:
   - household allowance = allowance per person × 2 with a fiscal partner, × 1 without;
   - Box 3 base = max(0, value on 1 January − household allowance);
   - household tax = base × deemed return × rate;
   - owner's share = base × owner's allocation × deemed return × rate.

   The estimate shows the household figures and the owner's share. It assumes this portfolio is the household's only Box 3 investment; the partner's other assets are not modelled.
4. **Reform (Q4).** No work now. The formula stays behind one domain function.
5. **Value on 1 January.** Holdings from transactions dated strictly before 1 January × the last close on or before 1 January. The approved D07 design labels the column "Price on first trading day". That is a design deviation; the screen labels it "Last close on or before 1 Jan".
6. **Projection shape** (proposed — owner to confirm at plan review). Instead of a per-Symbol, per-day table, Taxation keeps one **holding movement** row per Portfolio buy or sell: transaction ID, SymbolId, trade date and signed share change (+ for a buy, − for a sell). Fees and dividends change no shares and are not stored. Recorded and imported transactions insert rows, an edit replaces the row, and a delete removes it and leaves a tombstone. Shares held on 1 January = the sum per Symbol of the movements dated before it. Handlers record processed event IDs in Taxation's inbox (spec 02). An event older than the one that last touched a transaction is a no-op; event IDs are UUIDv7, so they are ordered.
7. **Events consumed.** `TransactionRecorded`, `TransactionEdited`, `TransactionDeleted` (spec 04) and `TransactionsImported` (spec 05). The recorded, edited and imported events must carry the transaction ID, type, SymbolId, trade date and quantity; the deleted event must carry the transaction ID. Whichever of 05 and 07 lands second adds the `TransactionsImported` handler.
8. **Prices.** Read through one call to spec 03's `adjusted_close_series_batch(symbol_ids, period)` over the 31 days up to and including 1 January, taking each Symbol's last point (proposed — owner to confirm at plan review). This is one query, where a per-Symbol `adjusted_close_series` call would trip the N+1 detector. A held Symbol with no close on or before 1 January shows "price missing", and no tax is shown for that year (proposed — owner to confirm at plan review).
9. **Validation.** Deemed return, rate and owner's allocation are decimal fractions between 0 and 1, shown as %. The allowance is ≥ 0 EUR. The owner's allocation must be 1 without a partner. Money rounds to 2 dp, at the boundary only (ADR 0004).
10. **Years.** The year picker offers every year from the year of the first transaction to next year (spec 14, as the D07 design shows; it was "to the current year"). The API answers any year from 2000 to next year (proposed — owner to confirm at plan review).
11. **API.** `GET /api/v1/box3/estimates/{year}`, `GET /api/v1/box3/rates` and `PUT /api/v1/box3/rates/{year}`. All need a session.
12. **Hand-worked examples** use made-up rates typed by hand in the tests, never real Belastingdienst figures recalled from memory. Example: value €182,400, allowance €57,000, deemed return 6.04 %, rate 36 % → base €125,400, tax €2,726.70. With a fiscal partner and a 50 % allocation → base €68,400, household tax €1,487.29, owner's share €743.64.
13. **Test seams.** (a) The Box 3 estimate query use case with fakes of the holdings projection, the rates repository and Market Data. (b) Taxation's event handlers fed Portfolio events give the expected shares on 1 January, including the same event twice and an out-of-order older event. (c) Property tests: the base equals the sum over Symbols of Portfolio's holdings on 1 January × the price used. The test feeds the handlers the events of a generated history and compares the result with spec 04's holdings function on the same history. The tax and the owner's share are never negative, and the share never exceeds the household tax. (d) Repositories and the projection against a real database. (e) The HTTP API, including the session check. (f) Frontend component tests for the Settings section and the Box 3 view.
14. **Design deviations.** D07's price column label (decision 5), and the fiscal-partner and allocation fields in the D02 Taxation settings table and the D07 calculation card (decision 3). Both are recorded in the plan.

## Further Notes

- Taxation was split from Portfolio because the rules are expected to change (architecture PRD). Keep it free of Portfolio internals so that change stays small.
