# Import session hardening: NUL bytes, insert limit, decimals, currencies

**Spec:** docs/specs/05-broker-csv-import.md (Grill Decisions override the body)
**Plan:** docs/plans/05-broker-csv-import/plan.md

**What to build:** the spec 05 cleanup items below, recorded as leftovers during the build and reviews and scheduled by the owner on 2026-11-28 ("Everything"). Each item is one acceptance criterion. If an item is already fixed on main, or no longer applies (for example after 05-09 added Spanish descriptions), say so with evidence in the report instead of changing code. Items that are docs only (glossary, manual, plan text) go to the doc-writer; implement the code and tests. Keep parsers strict (S7); use glossary terms; mutation-check every new guard or fix test.

**Blocked by:** see the task graph

**Status:** open

- [ ] (leftover 7) Import session: preview labels one currency for price/amount/fees without guarantee; ParsedRow unvalidated at construction; ParsedProduct.isin should be shared-kernel ISIN; 413 check after full read; no exact-5MB test; test imports helper from another test module — where: backend/src/app/portfolio/domain/imports.py, adapters/inbound, tests/portfolio — why: 02-r1 N1-N3 N5-N7
- [ ] (leftover 8) Import.confirmability: make matches required (05-04 confirm must pass them); break the imports<->product_matching import cycle; define EUR once; encode product_key safely in the URL (empty or '/' exchange codes) — where: backend/src/app/portfolio/domain/imports.py, product_matching.py, transaction.py, adapters/inbound — why: 03-r1 N1-N3 N6
- [ ] (leftover 10) PRIORITY: confirm inserts all new rows in one statement (11 params each); above ~2978 rows it exceeds the Postgres parameter limit and 500s; insert in chunks or cap rows per import — where: backend/src/app/portfolio/adapters/outbound/ledgers.py save_all — why: 04-r1 item 1
- [ ] (leftover 12) Event source taken from format while rows carry their own; non-IBKR formats default to DEGIRO; a broken row hides ledger refusals; one refusal reason lacks a row prefix — where: backend/src/app/portfolio/application/commands/confirm_import.py — why: 04-r1 items 5-6
- [ ] (leftover 13) Rows can mix currencies; a USD account fee is only refused at confirm; an Import stored before 05-10 has no line and no longer loads (only live previews) — where: backend/src/app/portfolio/domain/imports.py, confirm_import.py — why: 10-r1 items 3 and 7
- [ ] (leftover 14) read_row: refuse non-finite or huge Decimals (NaN, Infinity, quantity >= 1e22, money >= ~1e24) and catch decimal.InvalidOperation so parse never raises; runtime type check only covers quantity — where: backend/src/app/portfolio/domain/imports.py read_row/ParsedRow — why: 10-r2 new findings 1-2; parsers (06-08) should also reject these at their own boundary
- [ ] (leftover 15) PRIORITY: a NUL byte in a cell reaches the parsed row and makes the JSONB store fail (500), for every parser; strip or refuse at read_row — where: backend/src/app/portfolio/domain/imports.py read_row; parsers — why: 06-r1 item 9
- [ ] (leftover 42) NUL byte in a cell gives a 500; one-statement insert limit near 2,978 rows — where: portfolio import session — why: milestone M2 review
