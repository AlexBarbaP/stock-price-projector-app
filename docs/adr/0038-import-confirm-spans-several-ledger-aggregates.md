# 0038. Import confirm spans several ledger aggregates

- **Status:** accepted
- **Date:** 2026-11-25

## Context

Confirming an Import writes many Transactions. Portfolio keeps one `SymbolLedger` per Symbol and one `AccountLedger` for fees without a Symbol (spec 04), and the rule is that one command changes one aggregate (CLAUDE.md, ADR 0001). A file usually touches several Symbols, so strict adherence would mean one transaction per ledger, and a failure half way (a sell below zero on the third Symbol) would leave a partly imported file. Spec 05 requires the opposite: Grill Decision 10 makes confirm all-or-nothing (PRD F11, S7). A half-imported file is hard to repair, because the next upload would skip the written rows as duplicates and hide what is missing.

## Decision

`ConfirmImport` is a deliberate exception to "one command changes one aggregate". All-or-nothing wins, because the owner cannot tell afterwards which rows landed, and the cost of the exception is small: it is one user, and each ledger still enforces its own invariants.

It is contained as follows.

- **Accept first, save after.** Every affected ledger accepts its new rows (`record_all`, with spec 04's rules) before any ledger is saved. All refusals are collected and named, then raised once as `ImportNotConfirmableError`, so nothing is written.
- **One unit of work.** The ledgers (`get_many` and `save_all`, a bounded number of statements), the `TransactionsImported` event in the outbox and the deletion of the Import share the request's transaction. Any fault rolls all of it back.
- **Locks in a fixed order.** `SymbolLock` gains `acquire_all(symbol_ids)` (extends ADR 0032): one statement takes the Symbols' advisory locks in ascending key order, so two multi-Symbol confirms cannot deadlock, and a confirm cannot interleave with `RemoveSymbol` or a manual record for any of its Symbols.
- **Duplicates filtered up front.** One IN-list query on (source, external reference) finds rows already stored; the preview and confirm both use it. A row repeated within one file is a duplicate of the first. A Postgres unique-index violation aborts the whole transaction, so skipping by catching it (a savepoint per row) was rejected: it needs a statement per row and trips the N+1 detector. If a racing confirm inserts a duplicate after the filter, the unique index raises `DuplicateTransactionError`, which the HTTP adapter answers `409` ("the wallet changed meanwhile; nothing was written. Try again."). On retry the filter skips the row. This settles spec 04's leftover about a duplicate aborting the transaction.
- **No event for nothing.** If every row is a duplicate, no `TransactionsImported` event is published (nothing changed in the wallet), but the Import is still deleted.

## Consequences

- Confirm is refused in two stages: first confirmability and per-row Transaction rules (a malformed row), then the ledger rules (a sell below zero, a Symbol no longer tracked). A file with one of each reports the first kind only; the owner fixes it and sees the second on the next try. The response names rows by their position in the preview.
- The exception stays narrow: only `ConfirmImport` spans ledgers. No other command may, without a new ADR.
- Known limit: `save_all` inserts all new rows in one multi-VALUES statement with 11 parameters per row, and the duplicate IN-list uses 2 per row. Above roughly 2978 new rows the insert exceeds Postgres's 32767-parameter limit and fails with a 500. Logged as a priority leftover (insert in chunks, or cap rows per import with a clear problem detail).
- Racing confirms and multi-ledger version checks need real-database tests (leftover).
- Spec 07 adds the Taxation subscriber to `TransactionsImported`; the event carries no amounts.
