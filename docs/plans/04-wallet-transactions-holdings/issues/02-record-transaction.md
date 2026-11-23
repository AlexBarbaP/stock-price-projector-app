# 02: Transaction table, ledger repository, `RecordTransaction`, `POST /transactions`, outbox event

**Spec:** docs/specs/04-wallet-transactions-holdings.md (Grill Decisions override the body)
**Plan:** docs/plans/04-wallet-transactions-holdings/plan.md ("Shared contract for tickets 01–11" is binding)

**What to build:** One additive migration in the `portfolio` schema: `ledger` (with version), `transaction` (indexes on (`symbol_id`, `trade_date`) and (`trade_date`), unique partial index on (`source`, `external_reference`)), and the outbox via 02's helper from `app.platform.events`. `LedgerRepository` (loads one ledger's rows in one query, saves with an optimistic version check), the `SymbolCatalog` port and its adapter over `MarketdataApi.symbol_summaries`, `RecordTransaction` (checks the Symbol is tracked, loads the ledger, records, saves, publishes `TransactionRecorded` with the snapshot through 02's `EventPublisher` in the same transaction), and `POST /transactions` with typed request models per type (source `manual` for the API).

**Blocked by:** 01

**Status:** open

- [ ] Use-case tests (in-memory fakes, fixed Clock, ID generator): record each type; an unknown Symbol → error; an oversell → `NegativeHoldingError`; the event carries the full snapshot.
- [ ] API tests (real Postgres): create per type → 201 with the stored values rounded per ADR 0004; missing type-specific field → 422; oversell → 422 problem `negative-holding` with held and requested quantities; non-EUR → 422.
- [ ] A recorded transaction and its `TransactionRecorded` row are written in one database transaction; a rollback leaves neither.
- [ ] Two concurrent records on the same ledger: one wins, the other gets 409 (real Postgres).
- [ ] The unique partial index rejects a second row with the same (source, external reference) and allows many manual rows without one.
- [ ] Loading a ledger is one query regardless of its size (N+1 detector).
- [ ] `make codegen` run and the diff committed.
- [ ] Doc-writer: manual entry for adding a transaction by hand; `code-area-map.md` for `portfolio`.
