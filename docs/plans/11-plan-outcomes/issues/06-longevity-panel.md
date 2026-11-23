# 06: Longevity panel

**Spec:** docs/specs/11-plan-outcomes.md (Grill Decisions override the body)
**Plan:** docs/plans/11-plan-outcomes/plan.md ("Contracts with other specs" is binding)

**What to build:** The longevity panel on the Withdrawal plan screen (design D09): "At €24,000 a year, the portfolio is projected to last about N years (median), M years (pessimistic, 10th percentile)", "50+ years" when beyond the horizon, the assumptions line (10,000 seeded paths, Max period from the common history start, horizon), a what-if target field that queries without saving, the yearly lifetime snapshots as a table, and the advice notice.

**Blocked by:** 04

**Status:** open

- [ ] Distribution or snapshot chart with a table alternative
- [ ] Vitest with the client mocked: result, 50+ years, what-if target changes the query key only, snapshots table, notice
- [ ] Manual (doc-writer): longevity, its assumptions and limits; `code-area-map.md`
