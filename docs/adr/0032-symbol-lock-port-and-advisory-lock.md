# 0032. A `SymbolLock` port backed by a Postgres advisory lock

- **Status:** accepted
- **Date:** 2026-11-24

## Context

Portfolio and Market Data are separate modules with separate schemas (ADR 0001, ADR 0005), so no foreign key ties a Transaction to its Symbol. `RemoveSymbol` asks `PortfolioApi.symbol_in_use` and refuses removal while the Symbol has transactions (ADR 0029). That check can race with `RecordTransaction`: both run in their own transactions, the removal sees no transactions, the record sees the Symbol still tracked, and both commit. The result is an orphan Transaction for a removed Symbol. Milestone review M1 (O2) asked for this to be closed before the broker CSV import (spec 05), which records many transactions in bulk.

## Decision

A port `SymbolLock` (`app/ports/symbol_lock.py`, one method `acquire(symbol_id)`) serialises commands that must not interleave for one Symbol. Its adapter `SqlSymbolLock` (`app/platform/symbol_lock.py`) runs `pg_advisory_xact_lock` on the session's transaction, with the low 63 bits of the Symbol's UUID as the key. The lock is held until commit or rollback and is never released explicitly.

Three commands take it, before they read or check anything that depends on the Symbol: `RecordTransaction` and `EditTransaction` in Portfolio (edit locks the Symbol of the stored transaction; accounts-level fees without a Symbol take no lock), and `RemoveSymbol` in Marketdata. Each module reaches the port through `app/ports/`, so neither imports the other. A remove that waits for a record then sees the new transaction and is refused with 409; a record that waits for a remove finds the Symbol gone and fails cleanly. A real-Postgres concurrency test (`tests/portfolio/test_symbol_removal_race.py`) covers both orders.

## Consequences

- Records and edits for the same Symbol now run one after the other. For one user this costs nothing noticeable; a bulk import still serialises per Symbol only.
- The lock does not replace the ledger version check. Races between two writers on the same ledger, and on the account ledger (no Symbol, no lock), are still decided by the version check and `ConcurrentChangeError`.
- The advisory key space is shared with Notifications, which locks on `hashtextextended(fingerprint, 0)` (`notifications` adapter). A collision between a Symbol key and a fingerprint hash is practically impossible and would only cause a short wait, never a wrong result. Giving each user the two-key form of the lock (a namespace as the first key) is logged as a leftover.
- Any future command that must not interleave with a Symbol's removal takes the same lock. A new cross-module lock needs this port, not a direct SQL call.
- Tests use a no-op lock from `tests/support/symbol_lock.py` outside the concurrency test.

## Update (spec 05, ticket 04)

`SymbolLock` gained `acquire_all(symbol_ids)` for the import confirm (ADR 0038). It takes the locks of several Symbols in one statement, in ascending key order (the keys are sorted and `WITH ORDINALITY` keeps the order), so two multi-Symbol callers cannot deadlock. `ConfirmImport` is a fourth command that takes the lock, for every Symbol of its new rows, before it checks they are still tracked.
