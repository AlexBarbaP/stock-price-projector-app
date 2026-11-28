# Sample tests for cost basis and re-import, oversell property, glossary and manual

**Spec:** docs/specs/05-broker-csv-import.md (Grill Decisions override the body)
**Plan:** docs/plans/05-broker-csv-import/plan.md

**What to build:** the spec 05 cleanup items below, recorded as leftovers during the build and reviews and scheduled by the owner on 2026-11-28 ("Everything"). Each item is one acceptance criterion. If an item is already fixed on main, or no longer applies (for example after 05-09 added Spanish descriptions), say so with evidence in the report instead of changing code. Items that are docs only (glossary, manual, plan text) go to the doc-writer; implement the code and tests. Keep parsers strict (S7); use glossary terms; mutation-check every new guard or fix test.

**Blocked by:** see the task graph

**Status:** open

- [ ] (leftover 9) Plan shared contract and tickets 06-08: add BrokerStatementParser.market_exchange(broker_code) -> str | None (None = ask the owner), with tests for empty and unknown codes; added at run time by 05-03 — where: docs/plans/05-broker-csv-import/plan.md, issues/06-08 — why: 03-r1 item 5; plan edits belong to 05-99-close
- [ ] (leftover 11) Strengthen the never-oversells Hypothesis property (computed refuse-iff-negative oracle); rollback test fault after event/delete; tests for racing-duplicate 409, acquire_all and multi-ledger version check on real DB — where: backend/tests/portfolio/test_import_properties.py, test_import_confirm_api.py — why: 04-r1 items 2-4
- [ ] (leftover 30) Add 'Suggestion' (the single EUR listing of a missing product's ISIN on its exchange) to docs/GLOSSARY.md; domain type is ListingSuggestion — where: docs/GLOSSARY.md — why: New domain term from task 14; implementer may not edit the glossary
- [ ] (leftover 36) Re-import test not repeated for the Account sample and flex_1 — where: backend/tests/portfolio/test_sample_imports_api.py — why: review 09-r1 #5
- [ ] (leftover 38) Sample tests check shares and fees but not cost basis or realised gain — where: backend/tests/portfolio/test_sample_imports_api.py — why: milestone M2 review
- [ ] (leftover 40) Stale manual/fixture text; import.md lacks the non-EUR dividend exception — where: docs/manual/import.md; backend/tests/portfolio/fixtures — why: milestone M2 review
