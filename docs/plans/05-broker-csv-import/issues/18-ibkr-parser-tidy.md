# IBKR parser: BOA/BOS/EOA lines, sub-cent and positive fees

**Spec:** docs/specs/05-broker-csv-import.md (Grill Decisions override the body)
**Plan:** docs/plans/05-broker-csv-import/plan.md

**What to build:** the spec 05 cleanup items below, recorded as leftovers during the build and reviews and scheduled by the owner on 2026-11-28 ("Everything"). Each item is one acceptance criterion. If an item is already fixed on main, or no longer applies (for example after 05-09 added Spanish descriptions), say so with evidence in the report instead of changing code. Items that are docs only (glossary, manual, plan text) go to the doc-writer; implement the code and tests. Keep parsers strict (S7); use glossary terms; mutation-check every new guard or fix test.

**Blocked by:** see the task graph

**Status:** open

- [ ] (leftover 18) IBKR parser minor: a positive commission under half a cent passes as -0.00 fee; inconsistent error-message formatting; detect tested against made-up DEGIRO headers (use the real DEGIRO fixtures now on main) — where: backend/src/app/portfolio/adapters/outbound/ibkr_flex_parser.py, tests — why: 08-r1 minor items and item 5
- [ ] (leftover 37) IBKR manual says section headers on; that may also emit BOA/BOS/EOA lines the parser doesn't skip, so a fresh re-export could be rejected as unrecognised — where: backend/src/app/portfolio/adapters/outbound/ibkr_flex.py; docs/manual/import-session.md — why: milestone M2 review
- [ ] (leftover 39) Positive or sub-cent IBKR Other Fees rows block the import with an unclear reason — where: backend/src/app/portfolio/adapters/outbound/ibkr_flex.py — why: milestone M2 review
