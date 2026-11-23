# 04: Recalculate on transaction and valuation-settings events

**Spec:** docs/specs/10-withdrawal-plan.md (Grill Decisions override the body)
**Plan:** docs/plans/10-withdrawal-plan/plan.md ("Contracts with other specs" is binding)

**What to build:** Keeps the plan current when anything it reads changes (F28 minus the daily trigger, which is spec 12): handlers in `withdrawal.adapters.inbound` subscribe through `Subscription` and call `RecalculatePlan`.

**Blocked by:** 03

**Status:** open

- [ ] Handlers for `TransactionRecorded`, `TransactionEdited`, `TransactionDeleted` (trigger `transactions-changed`) and `ValuationSettingsChanged` (`valuation-settings-changed`); `TransactionsImported` too if spec 05 has landed, else a leftover
- [ ] A transaction in another year than the current one does not recalculate
- [ ] Tests: publish each event, `Dispatcher.run_once()`, assert one new snapshot; the same event delivered twice gives one snapshot; an event that changes nothing stores no snapshot
- [ ] Context map (doc-writer): withdrawal's consumed events and `PlanRecalculated`
