# 19: Plan outcomes, Record sale sheet, sale recorded and the empty plan states

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:** stories 110 to 118: the "Plan outcomes" heading; the baseline as one difference bar per year with the current year hatched, per-ETF blocks kept (decision 21), and a year with sales but no comparison shown as such; the longevity fan chart with the assumptions line and "until about {year}"; the what-if target as money with "Doesn't change your plan or settings."; the Record sale sheet (own title, help line, suggestion box, field help, two columns, a clean share count) built on the Wallet sheet from ticket 15; an oversell refused under Shares; the "Sale recorded" toast and "was N"; the no-plan, nothing-to-sell and no-sales-yet states.

Behaviour fix, failing test first: the baseline year table no longer shows "€ 0,00" for a year with sales but no comparison.

**Audit:** `audit/10-withdrawal-plan.md` WP-38 to WP-73, and the remaining WP-79V to WP-85V (WP-44 dropped).

**Blocked by:** 18, 15

**Status:** open

- [ ] Every finding ID listed above is applied or, if dropped, left as the plan says; the reviewer checks them against `docs/designs/images/` with the screenshot script
- [ ] Undrawn states built from design-system patterns, each recorded with `python3 scripts/backlog_report.py decision` (W15)
- [ ] Feature code uses only shared components, tokens and `lib/format.ts`; no derived value computed in the frontend (A11)
- [ ] Page tests (Vitest + Testing Library, mocked generated client) assert structure, copy and each state (filled, empty, loading, error, stale where drawn); e2e journeys updated to new labels and roles
- [ ] Doc-writer: manual pages and screenshots for these screens and `code-area-map.md` updated
