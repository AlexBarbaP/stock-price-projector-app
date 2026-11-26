# 0050. Withdrawal year and Withdrawal settings as two aggregates

- **Status:** accepted
- **Date:** 2026-11-26

## Context

Spec 10 (withdrawal plan) needs two kinds of owner input: a Yearly target with a dividends option for each calendar year, and the Valuation scaling multipliers, which do not depend on a year. One command changes one aggregate, so storing both in one record would make a target edit and a multiplier edit contend for the same row and the same invariants.

## Decision

Two aggregates in the `withdrawal` schema (migration `0002`):

- **Withdrawal year**: one row per calendar year (bounds 2000 to 2100). Holds the Yearly target (EUR, at least 0, at most 12 digits with 2 dp) and the dividends flag (default yes). `SetYearlyTarget` changes only this aggregate.
- **Withdrawal settings**: a single row (a boolean primary key with a check keeps it one), seeded with the default multipliers 1.50 overpriced, 0.75 on price, 0.00 underpriced. Each multiplier is 0 to 3 with at most 2 dp. `SetValuationScaling` changes only this aggregate.

The Previous target (the year before's target) is served by the year query so a form can prefill, but it is never copied into the new year. An unset year answers 200 with a null target and the default flag. Multipliers are always returned with two decimals, so a write and the read after it look the same.

No events are published yet. The event tables exist, but the triggers for recalculating the plan arrive with ticket 03 (`RecalculatePlan`).

## Consequences

- Target and multiplier edits never conflict, and each aggregate keeps its own invariants in its constructor.
- The multiplier check currently exists twice: in `WithdrawalSettings` and in `ValuationScaling` (task 10-01). Review recommended that `ValuationScaling` own the fields and the check, and that `WithdrawalSettings` hold a `scaling: ValuationScaling`. Whichever of 10-01, 10-02 or ticket 03 lands last folds the check in; the HTTP body is already nested as `scaling`, so the API does not change.
- The 2 dp rule for the target is checked at the HTTP model, not yet in the aggregate. A non-HTTP caller must pass at most 2 dp.
- Ticket 03 adds the events that make a target or multiplier change trigger a new plan.
