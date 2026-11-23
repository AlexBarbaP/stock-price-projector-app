# 11: Valuation section of the Settings screen

**Spec:** docs/specs/08-valuation-projections.md (Grill Decisions override the body)
**Plan:** docs/plans/08-valuation-projections/plan.md

**What to build:** The Valuation section of 01's Settings screen per the D02 design: target source radio (Consensus with four weight inputs, Monte Carlo noted "targets only, weight 0 in the score"; or a Default model select), thresholds, suggested period per window range, model parameters, minimum data points; a saved toast; validation errors from the API's problem details. Through the generated client only.

**Blocked by:** 05, 09

**Status:** open

- [ ] Vitest: loads the current settings; saving sends the full document and shows the toast; a 422 problem shows the field error
- [ ] Switching to Default model hides the weights and shows the model select
- [ ] After a save, cached projection and suggested-period queries are invalidated
- [ ] `docs/manual/` Settings page gains the Valuation section; `code-area-map.md` updated
