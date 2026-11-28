# 05: Valuation fields, defaults and reset, Monte Carlo weight as entered

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:** the valuation fields the Settings Valuation section and the Symbol valuation area need.

- Each model's share of the score, for the weights table.
- Valuation settings defaults and a reset endpoint.
- A per-model label and score on the projection's model rows.
- The ratio of the high target to the last close, for the limit-price sentence.
- An explanation of the target source (consensus or the default model, and why a fallback happened).
- The required sample count beside the actual count, for "not enough history".
- The Monte Carlo weight is stored as entered. Behaviour fix, failing test first: find where saving Valuation settings turns the Monte Carlo weight into 0. If the cause is frontend-only, keep an API test proving the backend stores what it is sent and record a decision that ticket 09 fixes the form.
- "Consensus of N models" counting is unchanged (decision 23).

**Audit:** Needs-backend items in `audit/02-settings.md` (Valuation tab) and `audit/09-symbol-valuation.md` (Needs backend summary); VA-72V dropped.

**Blocked by:** None (can start immediately)

**Status:** open

- [ ] HTTP API tests for each new field or endpoint, including the session requirement; N+1 detector stays green
- [ ] `openapi.json` and the generated client regenerated (`make codegen`) in the same commit
- [ ] New columns nullable or defaulted; a destructive migration is a hard stop
- [ ] New domain terms added to `docs/GLOSSARY.md` first; doc-writer updates the context map if a published interface changes
