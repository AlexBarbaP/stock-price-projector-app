# 10: Dashboard rebuilt

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:** the Dashboard per stories 18 to 28: five tiles in the designed grid (Portfolio value, Yearly progress and Unread notifications in one row; This month's plan and Valuation labels below); "Prices as of" badge in the Portfolio value title row; Yearly progress bar with the hatched projected segment; the plan tile with one primary Record sale and outline ones after it, and the advice notice only here (decision 4); Valuation labels rows covering every added symbol (decision 5); Unread notifications with a count pill and the latest three; no System status line (decision 2) and no Symbols tile; the stale plan amount; first-run and loading states.

**Audit:** `audit/01-shell-dashboard.md` DB-01 to DB-45V (DB-33 dropped).

**Blocked by:** 03, 07

**Status:** open

- [ ] Every finding ID listed above is applied or, if dropped, left as the plan says; the reviewer checks them against `docs/designs/images/` with the screenshot script
- [ ] Undrawn states built from design-system patterns, each recorded with `python3 scripts/backlog_report.py decision` (W15)
- [ ] Feature code uses only shared components, tokens and `lib/format.ts`; no derived value computed in the frontend (A11)
- [ ] Page tests (Vitest + Testing Library, mocked generated client) assert structure, copy and each state (filled, empty, loading, error, stale where drawn); e2e journeys updated to new labels and roles
- [ ] Doc-writer: manual pages and screenshots for these screens and `code-area-map.md` updated
