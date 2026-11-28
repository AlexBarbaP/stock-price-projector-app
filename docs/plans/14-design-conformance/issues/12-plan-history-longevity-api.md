# 12: Plan history detail, one snapshot by id, longevity percentiles and assumptions

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:** withdrawal fields for plan history and Plan outcomes.

- **History:** an event detail per entry (the sale, the old and new target or multiplier, limit prices, share counts changed against the previous snapshot); `GET /api/v1/withdrawal/plan/history/{snapshot_id}` for one snapshot.
- **Longevity:** percentile value series over time (for example yearly p10, p50 and p90), the assumptions (holdings value, monthly withdrawal, seeded, inflation-adjusted) and the end year. Spec 11's timing test stays green.
- **Baseline:** a year with sales but no comparison is marked as such in the response, not given a zero.

**Audit:** Needs-backend items in `audit/10-withdrawal-plan.md` sections 7 and 8 (WP-32, WP-33, WP-35, WP-36, WP-45, WP-48 to WP-56); the backend part of WP-43 and WP-44 dropped.

**Blocked by:** 07

**Status:** open

- [ ] HTTP API tests for each new field or endpoint, including the session requirement; N+1 detector stays green
- [ ] `openapi.json` and the generated client regenerated (`make codegen`) in the same commit
- [ ] New columns nullable or defaulted; a destructive migration is a hard stop
- [ ] New domain terms added to `docs/GLOSSARY.md` first; doc-writer updates the context map if a published interface changes
