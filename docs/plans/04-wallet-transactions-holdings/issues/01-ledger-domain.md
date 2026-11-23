# 01: Transaction types, `SymbolLedger` and `AccountLedger`, average cost and gains (pure domain)

**Spec:** docs/specs/04-wallet-transactions-holdings.md (Grill Decisions override the body)
**Plan:** docs/plans/04-wallet-transactions-holdings/plan.md ("Shared contract for tickets 01–11" is binding)

**What to build:** The pure `portfolio` domain: `Transaction` with per-type validation (EUR only), `TransactionType`, `TransactionSource`, `SymbolLedger` (record, replace, remove; replays the dated sequence in Grill Decision 7's order and raises `NegativeHoldingError` with date, held and requested quantities), `AccountLedger` (Symbol-less fees) and `SymbolLedger.holding()` returning `Holding` (shares, average cost, cost basis, realized gain, dividends, fees paid) with buy fees **outside** the cost basis (Grill Decision 1). No I/O, no clock, no randomness, unrounded maths.

**Blocked by:** None

**Status:** open

- [ ] The worked example of Grill Decision 2 is a unit test with hand-typed numbers (average cost €110.0000, cost basis €1,650.00, realized €100.00, fees paid €5.00, shares 15).
- [ ] At least three more hand-worked examples: a full sell to zero then a fresh buy (average resets); same-date buy and sell (order rule); a dividend and a Symbol-less fee (fees paid, no effect on cost).
- [ ] Per-type validation: missing or forbidden fields per type, non-positive quantity or price, negative fees, non-EUR Money are each rejected with a clear domain error.
- [ ] Hypothesis properties over valid sequences: shares never negative at any date; cost basis never negative; realized + unrealized = V + S − B (within 10⁻¹² at any price); removing a transaction then recording it again restores the holding; a sequence that would go negative raises `NegativeHoldingError`.
- [ ] Architecture tests pass (pure domain, frozen value objects, no public setters).
- [ ] Doc-writer: glossary Transaction, Holding, Average cost, Cost basis, Realized gain, Unrealized gain, Fees paid, Ledger; ADR "One ledger aggregate per Symbol; fees outside the cost basis".
