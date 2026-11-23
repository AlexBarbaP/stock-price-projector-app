# 05: Baseline panel

**Spec:** docs/specs/11-plan-outcomes.md (Grill Decisions override the body)
**Plan:** docs/plans/11-plan-outcomes/plan.md ("Contracts with other specs" is binding)

**What to build:** The baseline comparison panel on the Withdrawal plan screen (design D09): per year, per symbol actual vs baseline average price and proceeds, the difference (€ and %), total proceeds, flagged months, a small bar chart with "Show as table", "no sales yet" state, and the advice notice.

**Blocked by:** 02

**Status:** open

- [ ] Values from the API only; chart uses the project's chart setup from spec 03/08
- [ ] Vitest with the client mocked: filled years, current year partial, empty state, table alternative, notice
- [ ] Manual (doc-writer): reading the baseline comparison; `code-area-map.md`
