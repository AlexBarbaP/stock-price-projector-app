# 07: Withdrawal plan screen

**Spec:** docs/specs/10-withdrawal-plan.md (Grill Decisions override the body)
**Plan:** docs/plans/10-withdrawal-plan/plan.md ("Contracts with other specs" is binding)

**What to build:** The Withdrawal plan screen from design D09: progress summary (withdrawn, target, projected year-end, soft-target note), month table (past months with actual withdrawals; current month emphasised; label badge and multiplier; suggested amount; sales lines with ETF, whole shares, limit price; skipped ETFs with their reason; "Nothing to sell this month"), plan history timeline, the advice notice and the no-target empty state linking to Settings.

**Blocked by:** 03

**Status:** open

- [ ] Route under the shell's Withdrawal plan navigation item, TanStack Query keys on the API inputs
- [ ] All values come from the API; no arithmetic in the UI
- [ ] Vitest + Testing Library with the client mocked: filled plan (E4-like data), nothing-to-sell month, no-target state, history list, the notice present
- [ ] Page usable in under 1 s with 10 symbols (API N+1 already covered); manual (doc-writer): reading the plan; `code-area-map.md`
