# 18: Withdrawal plan header, progress, Why card, month table and plan history rebuilt

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:** stories 102 to 109: the header with meta line, "Prices as of" chip, "Plan history" and "Withdrawal settings"; the designed grid; the progress card (navy bar, hatched still-planned segment, dividends included, projected share); the "Why {month}'s amount" card; the "Month by month" table card (Sale, Shares, Limit price, ≈ Value, Status, Action; one row per sale; recorded sales; past months collapsed; per-ETF label badges; Planned and Recorded badges; each month's own label and multiplier; not-needed ETFs and the not-covered amount; the nothing-to-sell state); the advice notice in its box; the plan history card with event detail and "View snapshot".

**Audit:** `audit/10-withdrawal-plan.md` WP-01 to WP-37, and WP-79V to WP-85V where they concern these sections.

**Blocked by:** 03, 07, 12

**Status:** open

- [ ] Every finding ID listed above is applied or, if dropped, left as the plan says; the reviewer checks them against `docs/designs/images/` with the screenshot script
- [ ] Undrawn states built from design-system patterns, each recorded with `python3 scripts/backlog_report.py decision` (W15)
- [ ] Feature code uses only shared components, tokens and `lib/format.ts`; no derived value computed in the frontend (A11)
- [ ] Page tests (Vitest + Testing Library, mocked generated client) assert structure, copy and each state (filled, empty, loading, error, stale where drawn); e2e journeys updated to new labels and roles
- [ ] Doc-writer: manual pages and screenshots for these screens and `code-area-map.md` updated
