# 07: Plan and month fields, recorded sales via portfolio, sale labels from the snapshot, scaling defaults and reset

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:** the withdrawal fields the Dashboard, Settings Withdrawal and Withdrawal plan screens need.

- **Plan:** `prices_as_of` and a stale flag for the prices the plan used; the still-planned and projected shares of the target; dividends included in the withdrawn figure.
- **Month:** its own label, multiplier and base amount (kept with the plan, so past months are not relabelled with today's label); the amount left at the start, months left and the carried-in amount; past withdrawals split into sales and dividends; recorded sales (symbol, shares, fill price, net proceeds, trade date, transaction id) read through portfolio's published interface; the amount not covered by whole shares; eligible ETFs not needed (with label and score).
- **Suggested and skipped sales:** the valuation label and score from the plan snapshot; the previous share count ("was N").
- **Scaling:** defaults and a reset endpoint. The underpriced multiplier stays editable in the API.
- Snapshots stored before this change read the new fields as null, not as an error.

**Audit:** Needs-backend items in `audit/10-withdrawal-plan.md` sections 1 to 6 and 9 to 12 (WP-02, WP-08, WP-09, WP-11, WP-18 to WP-22, WP-25, WP-26, WP-30, WP-71) and `audit/01-shell-dashboard.md` (Needs backend summary); the reset in `audit/02-settings.md` (Withdrawal tab). History and longevity fields are ticket 12. The backend part of WP-43 is dropped.

**Blocked by:** None (can start immediately)

**Status:** open

- [ ] HTTP API tests for each new field or endpoint, including the session requirement; N+1 detector stays green
- [ ] `openapi.json` and the generated client regenerated (`make codegen`) in the same commit
- [ ] New columns nullable or defaulted; a destructive migration is a hard stop
- [ ] New domain terms added to `docs/GLOSSARY.md` first; doc-writer updates the context map if a published interface changes
- [ ] Use-case test: a month's label and multiplier stay as computed after the current label changes
