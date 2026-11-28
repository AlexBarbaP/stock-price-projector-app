# 17: Import flow rebuilt

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:** stories 89 to 101: the stepper card; "Import transactions" with the step meta line and "Cancel import" in the header; Back and "Continue to {next step}" in each step card with the reason beside a disabled Continue; the detected-file card with size, "Detected" badge and "Choose another file"; upload copy listing all supported formats (decision 17); an unrecognised file naming its missing columns; the preview table with toolbar and All / New / Duplicate filter, ISIN under the product name (decision 16), unreadable rows as found; Match rows in two columns with radio cards (currency, venue), counts, each blocking reason once; ignored rows, suggestion buttons and the other-exchange choice kept and styled (decisions 18 and 24); duplicates with their earlier import date; the Confirm summary per product; "Nothing new to import"; "Import complete" and "Import session expired".

Behaviour fixes, each with a failing test first: an import with nothing new cannot be confirmed; blocking reasons are shown once.

**Audit:** `audit/07-import.md` IM-01 to IM-71V (IM-31, IM-49 and IM-71V dropped; IM-19 and IM-27 adjusted by decision 17).

**Blocked by:** 03, 11

**Status:** open

- [ ] Every finding ID listed above is applied or, if dropped, left as the plan says; the reviewer checks them against `docs/designs/images/` with the screenshot script
- [ ] Undrawn states built from design-system patterns, each recorded with `python3 scripts/backlog_report.py decision` (W15)
- [ ] Feature code uses only shared components, tokens and `lib/format.ts`; no derived value computed in the frontend (A11)
- [ ] Page tests (Vitest + Testing Library, mocked generated client) assert structure, copy and each state (filled, empty, loading, error, stale where drawn); e2e journeys updated to new labels and roles
- [ ] Doc-writer: manual pages and screenshots for these screens and `code-area-map.md` updated
