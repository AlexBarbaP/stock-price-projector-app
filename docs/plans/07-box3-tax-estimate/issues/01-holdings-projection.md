# 01: Taxation holdings projection from Portfolio transaction events

**Spec:** docs/specs/07-box3-tax-estimate.md (Grill Decisions override the body)
**Plan:** docs/plans/07-box3-tax-estimate/plan.md ("Contracts with other specs" is binding)

**What to build:** in `taxation`:

- a holding movement table (transaction ID, SymbolId, trade date, signed share change, last event ID, tombstone) and the inbox table (spec 02 template), both in the `taxation` schema;
- idempotent handlers for `TransactionRecorded`, `TransactionEdited` and `TransactionDeleted`, registered with spec 02's dispatcher;
- a read port, "shares held per Symbol before a date" (Grill Decision 6).

**Blocked by:** —

**Status:** open

- [ ] A buy inserts +quantity and a sell −quantity. Fees and dividends store nothing. An edit replaces the row (and removes it if the transaction is no longer a buy or sell). A delete removes the row and leaves a tombstone
- [ ] Each handler records the event ID in Taxation's inbox in the same transaction as its effect: a redelivered event is a no-op. An event older (by UUIDv7 event ID) than the one that last touched the transaction is a no-op; an edit after a tombstone is ignored
- [ ] If `TransactionsImported` exists in `app.portfolio.application.api` (spec 05 landed), handle it here, inserting all of its movements in one statement. Otherwise record a decision saying spec 05 adds it
- [ ] If spec 04's events lack `type`, `symbol_id`, `trade_date` or `quantity`, raise a hard stop (it is a cross-spec contract change), and don't read the `portfolio` schema
- [ ] Shares held per Symbol before a date are read with one query
- [ ] Additive Alembic migration in the `taxation` environment. No cross-schema references; the architecture tests pass
- [ ] Seam (b) tests: feeding events gives the expected shares on 1 January, including the same event twice, an out-of-order older edit, and delete-then-edit
- [ ] Seam (d): the repository and projection against a real database, with the N+1 detector passing
- [ ] Glossary: Holding movement. Context map updated: Taxation consumes the three events and the payload it needs (doc-writer)
