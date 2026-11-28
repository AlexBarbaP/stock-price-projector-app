# Import screen follow-ups: refused-row lines, focus, blocked state, error paths

**Spec:** docs/specs/05-broker-csv-import.md (Grill Decisions override the body)
**Plan:** docs/plans/05-broker-csv-import/plan.md

**What to build:** the spec 05 cleanup items below, recorded as leftovers during the build and reviews and scheduled by the owner on 2026-11-28 ("Everything"). Each item is one acceptance criterion. If an item is already fixed on main, or no longer applies (for example after 05-09 added Spanish descriptions), say so with evidence in the report instead of changing code. Items that are docs only (glossary, manual, plan text) go to the doc-writer; implement the code and tests. Keep parsers strict (S7); use glossary terms; mutation-check every new guard or fix test.

**Blocked by:** see the task graph

**Status:** open

- [ ] (leftover 17) Import screen follow-ups: API could return refused rows' lines instead of preview positions (S2); move focus and announce each new step, keep focus when Continue/Confirm unmount, success frame as live region (P8); show the ticker on a matched product (P3); allow changing an ambiguous choice (P4); other 05-r1 non-blocking items — where: frontend/src/features/import/, portfolio confirm 409 — why: 05-r1 non-blocking
- [ ] (leftover 19) MatchStep.tsx:79 derives 'blocked' in the client; use !preview.can_confirm; re-pick test checks the cleared value, not browser behaviour — where: frontend/src/features/import/MatchStep.tsx, ImportPage.test.tsx — why: 05-r2 N1 N2
- [ ] (leftover 31) MatchStep ignores a failed suggestions request (404/410) instead of calling onGone — where: frontend/src/features/import/MatchStep.tsx — why: Expired import should go back like the preview does
- [ ] (leftover 32) Vitest for 409/422/502 add errors in the Match step — where: frontend/src/features/import/ImportPage.test.tsx — why: Only 503 is covered
