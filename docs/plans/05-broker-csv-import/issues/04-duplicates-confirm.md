# 04: Skip duplicates and confirm all-or-nothing with one `TransactionsImported` event

**Spec:** docs/specs/05-broker-csv-import.md (Grill Decisions override the body)
**Plan:** docs/plans/05-broker-csv-import/plan.md ("Shared contract for tickets 02–09" is binding)

**What to build:**

- Duplicate flags in the preview, from each row's fingerprint checked against stored external references (Grill Decision 6).
- `POST /imports/{id}/confirm`, which in one unit of work:
  - writes every new row as a spec 04 transaction (with its source, and the fingerprint as external reference) across the affected Symbol ledgers;
  - publishes one `TransactionsImported` event to the outbox in the same transaction;
  - then deletes the import (Grill Decisions 7 and 10).

**Blocked by:** 03

**Status:** open

- [ ] Duplicates are found with one query (an IN-list of fingerprints). Duplicate rows show as `duplicate` and are skipped. The preview counts new, duplicate, ignored and unreadable rows
- [ ] Confirm is refused (409, with the reasons listed) while `can_confirm` is false. Every spec 04 ledger rule runs on the new rows; any failure (for example a sell below zero) refuses the whole confirm, names the rows and writes nothing
- [ ] A failure injected after some rows are written rolls everything back (tested with a failing fake repository and with the real database)
- [ ] Each written transaction carries source `DEGIRO import` or `IBKR import` and its fingerprint. Fees without a product are written with no Symbol
- [ ] One `TransactionsImported` event (`import_id`, `source`, `transactions: [{transaction_id, type, symbol_id, trade_date, quantity}]`) is written in the same transaction and published in `app.portfolio.application.api`
- [ ] If spec 07's Taxation projection has landed, add its `TransactionsImported` handler with a replay (idempotency) test (Grill Decision 16). Otherwise record a decision saying 07 adds it
- [ ] If spec 04's transaction table has no external reference with a unique (source, external reference) index, raise a hard stop instead of changing the schema
- [ ] Property tests (Hypothesis, seam b): for any valid generated import, holdings never go negative, and confirming the same rows twice adds nothing the second time
- [ ] Seam (c) API tests: confirm; holdings (`GET /holdings`) updated right after; an overlapping import skips the existing rows; the 409 cases; 401 without a session; the N+1 detector passes
- [ ] ADR "Import confirm spans several ledger aggregates". Glossary: Fingerprint, Duplicate. Context map: `TransactionsImported` payload. Manual updated (doc-writer)
