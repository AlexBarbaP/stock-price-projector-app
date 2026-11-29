# 0029. One ledger aggregate per Symbol; fees outside the cost basis

- **Status:** accepted
- **Date:** 2026-11-24

## Context

Spec 04 (Grill Decisions 1, 2, 7) needs Transactions whose holdings never go negative, and a cost method that is simple to explain. Edits and deletes can reorder history, so a change in the past can break a later sell. One command changes one aggregate (CLAUDE.md), so the aggregate boundary decides what a command can check.

## Decision

One ledger aggregate per Symbol (`SymbolLedger`) holds that Symbol's Transactions, plus one `AccountLedger` for fees without a Symbol. Aggregates reference a Symbol by ID only. Each command (`record`, `replace`, `remove`) builds the new Transaction sequence, replays the whole sequence, and only then swaps it in. A refused command changes nothing. A sell that would take shares below zero on its date raises `NegativeHoldingError`; other refusals are `InvalidTransactionError` (a subclass of `InvalidValueError`) and `UnknownTransactionError`. The ledger's `version` is read-only in the domain; the repository checks and bumps it. That is optimistic concurrency: a save whose version was overtaken fails with `ConcurrentChangeError`, which the HTTP adapter answers as 409, and nothing is saved.

Replay order is by trade date; on the same date buys, then sells, then dividends and fees, then recording order. A buy and a sell on one day therefore never fail for order alone.

Cost uses the average-cost method. Buy fees stay outside the cost basis: fees of every kind go to Fees paid only, so the Cost basis is the sum of quantity x price. A sell removes quantity x average cost from the basis and adds proceeds minus that to the Realized gain. A sell to zero clears the basis, so the next buy starts a fresh average.

The domain maths is unrounded `Decimal`. Rounding happens only at the boundary when stored or shown (ADR 0004).

A no-op edit (every value equal to the stored one) changes nothing: no version bump and no `TransactionEdited`. The domain refuses quantities above 6 dp and prices above 4 dp; inputs are rounded at the boundary first.

## Consequences

- Whole-sequence validation costs a replay per command, which is fine for one owner's Symbol history.
- An edit or delete in the past is refused if it would leave any later date negative.
- Holdings are derived, never stored; later tickets build projections for reads.
- Note (2026-11-29, task 14-34): reads are strict. A stored ledger that would take shares below zero fails loudly (500), never floored. Only a what-if read (`on` or `leaving_out`) floors uncovered sells at 0, through `what_if_holding`, a pure function outside the aggregate; only `shares` is meaningful there.
- Gains and cost basis exclude fees, so a later tax or performance view must add Fees paid itself if it wants net figures.
- Changing the cost method or the same-date order needs a new ADR.
