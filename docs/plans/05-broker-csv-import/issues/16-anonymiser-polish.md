# Anonymiser polish from the 05-01 reviews

**Spec:** docs/specs/05-broker-csv-import.md (Grill Decisions override the body)
**Plan:** docs/plans/05-broker-csv-import/plan.md

**What to build:** the spec 05 cleanup items below, recorded as leftovers during the build and reviews and scheduled by the owner on 2026-11-28 ("Everything"). Each item is one acceptance criterion. If an item is already fixed on main, or no longer applies (for example after 05-09 added Spanish descriptions), say so with evidence in the report instead of changing code. Items that are docs only (glossary, manual, plan text) go to the doc-writer; implement the code and tests. Keep parsers strict (S7); use glossary terms; mutation-check every new guard or fix test.

**Blocked by:** see the task graph

**Status:** open

- [ ] (leftover 1) Anonymiser column lists are guesses at real DEGIRO/IBKR headers; confirm against the samples in tickets 06-08; owner must eyeball free-text columns — where: backend/tools/anonymise_export.py — why: 05-01 implementer; never saw a real file
- [ ] (leftover 2) Anonymiser copies the scanner's regexes; share them — where: backend/tools/anonymise_export.py — why: 01-r1 NB-S1
- [ ] (leftover 3) Only nine fake IBKR accounts (U0000002-9); a tenth fails the scan — where: backend/tools/anonymise_export.py, fake_identifiers.allow — why: 01-r1 NB-1
- [ ] (leftover 4) Anonymiser test gaps listed in review — where: backend/tests/tools/test_anonymise_export.py — why: 01-r1 NB-3
- [ ] (leftover 5) Scaling changes the number of decimals; keep the source precision — where: backend/tools/anonymise_export.py — why: 01-r1 NB-4
- [ ] (leftover 6) Anonymiser: a data row matching two column names is taken as a header; any 3-letter word passes as a currency; DEGIRO dot-decimal 1.500 scaled as thousands — where: backend/tools/anonymise_export.py — why: 01-r2 items 2-4
