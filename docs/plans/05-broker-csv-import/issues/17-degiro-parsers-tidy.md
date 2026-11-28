# DEGIRO parsers: shared loop, Local value, fee word boundary, check order

**Spec:** docs/specs/05-broker-csv-import.md (Grill Decisions override the body)
**Plan:** docs/plans/05-broker-csv-import/plan.md

**What to build:** the spec 05 cleanup items below, recorded as leftovers during the build and reviews and scheduled by the owner on 2026-11-28 ("Everything"). Each item is one acceptance criterion. If an item is already fixed on main, or no longer applies (for example after 05-09 added Spanish descriptions), say so with evidence in the report instead of changing code. Items that are docs only (glossary, manual, plan text) go to the doc-writer; implement the code and tests. Keep parsers strict (S7); use glossary terms; mutation-check every new guard or fix test.

**Blocked by:** see the task graph

**Status:** open

- [ ] (leftover 16) DEGIRO transactions parser: amount takes the Price currency not the Local value's own column; Local value sign vs quantity not checked; real exports likely carry an AutoFX Fee column (expect in 09); fixtures use real public ISINs not ZZTEST; ordinal advances inconsistently on row errors; Unicode digits accepted and abs() rounds to 28 digits — where: backend/src/app/portfolio/adapters/outbound/degiro_transactions.py, degiro_format.py, fixtures — why: 06-r1 items 3-8
- [ ] (leftover 20) DEGIRO account parser: share the parse loop, header handling, detect and fingerprint builder with degiro_transactions.py; a fee row with a product name but no ISIN becomes account-level; first row's currency decides the non-EUR check per ISIN; >2 dp amounts keep raw digits in fingerprints (both DEGIRO parsers) — where: backend/src/app/portfolio/adapters/outbound/degiro_account.py, degiro_transactions.py, degiro_format.py — why: 07-r1 S1 P3-P5
- [ ] (leftover 21) DEGIRO account parser: fee-first substring matching would turn e.g. 'Coffee refund' into a fee (word-boundary match; check on the real sample in 09); English currency-fee test pins nothing alone; move a mid-file test constant; add a committed test that the IBKR parser refuses the Account files — where: backend/src/app/portfolio/adapters/outbound/degiro_account.py, tests — why: 07-r2 new non-blocking
- [ ] (leftover 22) Spanish DEGIRO export headers are not recognised (owner's account exports in Spanish by default; switching DEGIRO to English is the workaround) — where: backend/src/app/portfolio/adapters/outbound/degiro_transactions.py, degiro_account.py, backend/tools/anonymise_export.py — why: Owner decision on ticket 11: AutoFX Fee only; Spanish headers out of scope
- [ ] (leftover 23) Test that an AutoFX row's duplicate fingerprint matches the no-AutoFX form — where: backend/tests/portfolio/test_degiro_transactions_parser.py — why: Review 11-r2 optional; fingerprint code unchanged, so criterion met without it
- [ ] (leftover 24) Parsers rebuild RowError(outcome.line, outcome.reason) instead of appending outcome — where: degiro_transactions.py, degiro_account.py, ibkr_flex_parser.py — why: Review 12-r2 N1, cosmetic
- [ ] (leftover 34) Non-EUR dividend ignore runs before ISIN and sign checks, so a USD dividend with a bad ISIN or negative amount is ignored instead of a row error — where: backend/src/app/portfolio/adapters/outbound/degiro_account.py:173 — why: review 09-r1 #1; strictness S7 edge
- [ ] (leftover 35) Public EUR constant breaks the module's underscore naming; exact-match 'ingreso' needs a why-comment — where: backend/src/app/portfolio/adapters/outbound/degiro_account.py — why: review 09-r1 #2, #3
