# Provider lookups: same-name ticker, DB transaction, cassette and concurrency tests

**Spec:** docs/specs/05-broker-csv-import.md (Grill Decisions override the body)
**Plan:** docs/plans/05-broker-csv-import/plan.md

**What to build:** the spec 05 cleanup items below, recorded as leftovers during the build and reviews and scheduled by the owner on 2026-11-28 ("Everything"). Each item is one acceptance criterion. If an item is already fixed on main, or no longer applies (for example after 05-09 added Spanish descriptions), say so with evidence in the report instead of changing code. Items that are docs only (glossary, manual, plan text) go to the doc-writer; implement the code and tests. Keep parsers strict (S7); use glossary terms; mutation-check every new guard or fix test.

**Blocked by:** see the task graph

**Status:** open

- [ ] (leftover 25) ticker query cannot keep a listing confirmed by the same-name rule — where: yahoo.py search/_isin_for — why: Ticket 13 scope note; review 13-r2 N4
- [ ] (leftover 26) Unrecorded-cassette failure message does not name the missing request — where: tests/marketdata/test_yahoo_provider.py — why: Review 13-r2 N1
- [ ] (leftover 27) No recorded test exercises concurrent Yahoo lookups (SEARCH_CONCURRENCY=1 in tests) — where: tests/marketdata/test_yahoo_provider.py — why: Review 13-r2 N2
- [ ] (leftover 28) Test a ProviderUnavailableError from one candidate's metadata lookup in the ISIN name follow-up — where: tests/marketdata/test_yahoo_provider.py — why: Review 13-r3 N1
- [ ] (leftover 29) yahoo.py module docstring budget paragraph does not mention the ISIN name follow-up cost — where: backend/src/app/marketdata/adapters/outbound/yahoo.py — why: Doc-writer may not edit source; cost recorded in ADR 0042
- [ ] (leftover 33) Provider call while the request DB transaction is open in imports suggestions, symbols search and add-symbol routes — where: backend/src/app/portfolio/adapters/inbound/imports_http.py:312 — why: Contradicts ADR 0027's comment; pre-existing pattern
- [ ] (leftover 41) Suggestions route calls the provider while the request DB transaction may be open — where: portfolio/marketdata suggestions route — why: milestone M2 review
