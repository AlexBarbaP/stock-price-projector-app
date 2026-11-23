# 09: Dashboard plan and progress tiles

**Spec:** docs/specs/10-withdrawal-plan.md (Grill Decisions override the body)
**Plan:** docs/plans/10-withdrawal-plan/plan.md ("Contracts with other specs" is binding)

**What to build:** The "This month's plan" tile (amount, ETF lines with shares and limit price, Record sale quick action opening the sheet from 08, advice notice) and the "Yearly progress" tile (withdrawn / target, projected year-end, progress bar) on the Dashboard from spec 01 (design D02), plus the "Set your yearly target" empty state.

**Blocked by:** 08

**Status:** open

- [ ] Both tiles read `GET /api/v1/withdrawal/plan`; one query shared by both
- [ ] Record sale is one click from the Dashboard; after saving, both tiles refresh
- [ ] Vitest with the client mocked: filled tiles, nothing to sell, no target, notice on both tiles
- [ ] Manual (doc-writer): the Dashboard tiles; `code-area-map.md`
