# 06: Withdrawal section on the Settings screen

**Spec:** docs/specs/10-withdrawal-plan.md (Grill Decisions override the body)
**Plan:** docs/plans/10-withdrawal-plan/plan.md ("Contracts with other specs" is binding)

**What to build:** The Withdrawal section of Settings (design D02): yearly target € for the current year (prefilled from `previous_target` when unset), "Dividends count toward the target" toggle, scaling multipliers. Saves through the generated client; no calculation in the UI.

**Blocked by:** 02

**Status:** open

- [ ] Section built on the Settings layout from spec 01, saved toast, validation errors from problem details shown per field
- [ ] Vitest + Testing Library with the generated client mocked: load, prefill from `previous_target`, save, validation error
- [ ] Manual (doc-writer): the Withdrawal settings, including what the multipliers do; `code-area-map.md` updated
