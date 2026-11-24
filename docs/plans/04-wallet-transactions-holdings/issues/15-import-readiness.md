# 15 Import readiness: duplicate references and the removal race (cleanup)

Leftovers 3 and 8; milestone review M1 O2 asked for this before spec 05.

## Acceptance criteria

- The repository maps a violation of the (source, external_reference) unique index to a `DuplicateTransactionError` (published from `app.portfolio.application.api`) instead of a raw IntegrityError; test it.
- The repository refreshes its loaded snapshot after `save`, so a second save on the same instance does not re-insert rows; test it.
- Recording or editing a transaction for a Symbol cannot interleave with removing that Symbol: both paths take a transaction-scoped Postgres advisory lock on the Symbol ID through a small port (e.g. `SymbolLock` in `app/ports/`, adapter in `app/platform/`), or record an ADR accepting the race — prefer the lock. A real-Postgres concurrency test shows either the removal is refused or the record fails cleanly; no orphan transaction.
- Doc step: ADR if the lock is a new cross-module mechanism; context map.
- `make check` passes.
