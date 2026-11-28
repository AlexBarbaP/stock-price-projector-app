# 16: Performance section and Box 3 estimate rebuilt

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:** stories 83 to 88: a Performance card with Portfolio value, Net invested and Difference tiles, period buttons, a stepped net-invested line, a green or red fill between the lines, carried-forward marks in the table; Box 3 with the "Wallet / Box 3 estimate" trail, an Estimate badge, the notice, a holdings table with ISIN, a "Rates for {year}" card, a numbered calculation ending in "Estimated tax {year}", a year picker including next year with "No value for 1 jan {year} yet", missing rates as a warning with "Add rates", rates with two decimals, the column label "Last close on or before 1 Jan" (decision 14) and fiscal partner fitted in (decision 12).

**Audit:** `audit/08-performance-box3.md` PF-01 to PF-31V and BX-01 to BX-30V (BX-11 and BX-24 dropped).

**Blocked by:** 15, 06, 11

**Status:** open

- [ ] Every finding ID listed above is applied or, if dropped, left as the plan says; the reviewer checks them against `docs/designs/images/` with the screenshot script
- [ ] Undrawn states built from design-system patterns, each recorded with `python3 scripts/backlog_report.py decision` (W15)
- [ ] Feature code uses only shared components, tokens and `lib/format.ts`; no derived value computed in the frontend (A11)
- [ ] Page tests (Vitest + Testing Library, mocked generated client) assert structure, copy and each state (filled, empty, loading, error, stale where drawn); e2e journeys updated to new labels and roles
- [ ] Doc-writer: manual pages and screenshots for these screens and `code-area-map.md` updated
