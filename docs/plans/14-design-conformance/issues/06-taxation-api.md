# 06: Box 3 ISIN, deemed return, 1 January not reached, delete rates, next year, years without rates

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:** taxation fields for Box 3 and Settings Taxation.

- ISIN on Box 3 estimate lines; the deemed-return amount on the estimate.
- A state for "1 January not reached yet" (the estimate for next year returns it instead of an error).
- The year range extended to next year (decision 13).
- Deleting a year's rates.
- The years without rates, for the "No rates set" row.
- Fiscal partner and allocation unchanged (decision 12).

**Audit:** Needs-backend items in `audit/08-performance-box3.md` (BX-*) and `audit/02-settings.md` (Taxation tab).

**Blocked by:** None (can start immediately)

**Status:** open

- [ ] HTTP API tests for each new field or endpoint, including the session requirement; N+1 detector stays green
- [ ] `openapi.json` and the generated client regenerated (`make codegen`) in the same commit
- [ ] New columns nullable or defaulted; a destructive migration is a hard stop
- [ ] New domain terms added to `docs/GLOSSARY.md` first; doc-writer updates the context map if a published interface changes
