# 13: Symbols and the Symbol page header and states rebuilt

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:** stories 56 to 63: a "Find a listing to add" card with search icon, help text and results table; an "Added symbols" card (Symbol with ISIN under the name, Exchange as name and code, Ticker, Last price, "As of" date; sorted by name by the API); Remove kept and styled (decision 6); the empty-search block, no-results block with "Clear search", "Symbol added" toast; the Symbol header row (name, ISIN, exchange, ticker, currency); the stale warning as title and body (decision 8); the backfilling loading card with the valuation area kept visible. The valuation area itself is ticket 14.

**Audit:** `audit/05-symbols.md` SY-01 to SY-58V (SY-29 and SY-32 dropped).

**Blocked by:** 03, 04

**Status:** open

- [ ] Every finding ID listed above is applied or, if dropped, left as the plan says; the reviewer checks them against `docs/designs/images/` with the screenshot script
- [ ] Undrawn states built from design-system patterns, each recorded with `python3 scripts/backlog_report.py decision` (W15)
- [ ] Feature code uses only shared components, tokens and `lib/format.ts`; no derived value computed in the frontend (A11)
- [ ] Page tests (Vitest + Testing Library, mocked generated client) assert structure, copy and each state (filled, empty, loading, error, stale where drawn); e2e journeys updated to new labels and roles
- [ ] Doc-writer: manual pages and screenshots for these screens and `code-area-map.md` updated
