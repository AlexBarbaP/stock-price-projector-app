# 13: Dashboard valuation labels tile

**Spec:** docs/specs/08-valuation-projections.md (Grill Decisions override the body)
**Plan:** docs/plans/08-valuation-projections/plan.md

**What to build:** The Valuation labels tile in 01's Dashboard per the D02 design: one row per added symbol with name, label badge and score, linking to its Symbol screen; empty and loading states; from `GET /api/v1/valuation/labels` through the generated client (one request, no per-row calls).

**Blocked by:** 12

**Status:** open

- [ ] Vitest: rows render name, label and score; a row links to the symbol's screen; an empty state when there are no labels
- [ ] Loading skeleton while the request is pending
- [ ] `docs/manual/` Dashboard page and `code-area-map.md` updated
