---
id: "07"
title: Box 3 tax estimate
depends_on: ["04", "D02", "D07"]
prd_refs: [F15, F35, A6, A7, A8, A10]
modules: [taxation, portfolio, marketdata]
---
# 07 — Box 3 tax estimate

> Draft synthesised from the PRDs. Not grilled yet (W2). Status and readiness live in docs/BACKLOG.md.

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

## Further Notes

- Taxation was split from Portfolio because the rules are expected to change (architecture PRD). Keep it free of Portfolio internals so that change stays small.
