# 03: `EditTransaction` and `DeleteTransaction` with whole-sequence validation and events

**Spec:** docs/specs/04-wallet-transactions-holdings.md (Grill Decisions override the body)
**Plan:** docs/plans/04-wallet-transactions-holdings/plan.md ("Shared contract for tickets 01–11" is binding)

**What to build:** `EditTransaction` (type and Symbol can't change; date, quantity, price, fees, amount can) and `DeleteTransaction`, each loading the one ledger, replaying the whole dated sequence and saving; `PUT /transactions/{id}` and `DELETE /transactions/{id}`; events `TransactionEdited` (before and after snapshots) and `TransactionDeleted` (snapshot) in the same transaction.

**Blocked by:** 02

**Status:** open

- [ ] Use-case tests: an edit that lowers an earlier buy below a later sell is rejected naming the date; a delete of a buy that a later sell needs is rejected; moving a sell's date earlier than its buy is rejected; valid edits and deletes update the holding.
- [ ] Changing type or Symbol on edit is a 422 problem saying to delete and add instead.
- [ ] API tests: edit and delete per type; unknown ID → 404; broken later holding → 422 `negative-holding`; lost race → 409.
- [ ] Event-flow test: edit and delete write their events with the right snapshots in the same transaction.
- [ ] `make codegen` run and the diff committed.
- [ ] Doc-writer: manual entries for editing and deleting transactions.
