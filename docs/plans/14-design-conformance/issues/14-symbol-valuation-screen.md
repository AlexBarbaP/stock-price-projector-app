# 14: Symbol valuation area rebuilt

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:** stories 64 to 73: one "Price and targets" chart (the D04 price chart goes); cards in the order controls, "Valuation score" beside "Suggested limit sell price" (5/7 grid), "Price and targets", "Model comparison"; filled label badges; model colours, a legend of toggle buttons with Price and the target-source chip; room for end labels; too-few-data and fallback alerts with their actions; "—" cells with the reason under the model name (decision 19); per-model label and score; samples "have / need"; the limit-price ratio sentence; the recalculating state. Prices keep up to 4 decimals (decision 9).

**Audit:** `audit/09-symbol-valuation.md` VA-01 to VA-74V (VA-70V and VA-72V dropped).

**Blocked by:** 13, 05

**Status:** open

- [ ] Every finding ID listed above is applied or, if dropped, left as the plan says; the reviewer checks them against `docs/designs/images/` with the screenshot script
- [ ] Undrawn states built from design-system patterns, each recorded with `python3 scripts/backlog_report.py decision` (W15)
- [ ] Feature code uses only shared components, tokens and `lib/format.ts`; no derived value computed in the frontend (A11)
- [ ] Page tests (Vitest + Testing Library, mocked generated client) assert structure, copy and each state (filled, empty, loading, error, stale where drawn); e2e journeys updated to new labels and roles
- [ ] Doc-writer: manual pages and screenshots for these screens and `code-area-map.md` updated
