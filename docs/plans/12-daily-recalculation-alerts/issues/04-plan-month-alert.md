# 04: Daily plan recalculation and the "new plan month" notification

**Spec:** docs/specs/12-daily-recalculation-alerts.md (Grill Decisions override the body)
**Plan:** docs/plans/12-daily-recalculation-alerts/plan.md ("Contracts with other specs" is binding)

**What to build:** The second step of the chain end to end, from `ValuationsRecalculated` to a "New plan month" notification.

- `withdrawal` handles `ValuationsRecalculated` (inbox-idempotent): it runs spec 10's plan recalculation with trigger `daily` and the trading day, stores the snapshot and publishes `PlanRecalculated` as 10 does. Every trading day of a catch-up is recalculated (Grill Decision 1).
- `withdrawal` stores the last announced plan month (additive migration in `withdrawal`). On `is_latest` with source `daily`, a pure rule decides whether a new month started (plan month later than the announced one); if so it publishes `PlanMonthStarted` (plan month, snapshot ID, month amount) and stores the month, in the same transaction. No yearly target means no plan and no event (Grill Decision 13).
- `notifications` handles `PlanMonthStarted` with dedup key `month:<YYYY-MM>`, text per Grill Decision 15, link to the Withdrawal plan. Add the kind `plan_month_started` (severity `info`) to the API enum, run codegen, and give it its icon in the Notifications list, with a Vitest case.

**Blocked by:** 03

**Status:** open

- [ ] Seam 2: the new-month rule with hand-worked cases: same month, next month, a gap of several months (one, for the latest month), December → January, nothing announced yet.
- [ ] Seam 1: `DailyPricesUpdated` for a day in a new month (fixed Clock) leads to a new plan snapshot and exactly one "New plan month" notification with the month name and amount; the next day in the same month adds none.
- [ ] Seam 1: a catch-up from 28 Nov to 3 Dec stores one snapshot per plan month (the inputs fingerprint hashes the month, ADR 0052), not per trading day, and one December notification (aligned at close).
- [ ] Seam 1: the event delivered twice, and a `settings`-source `ValuationsRecalculated`, add no snapshot duplicate beyond spec 10's rules and no second notification.
- [ ] Seam 1: no yearly target set: no snapshot error, no notification; after the target is set, the next daily run announces the month.
- [ ] The plan recalculation reads valuations and holdings in batch (N+1 detector on the drain).
- [ ] Migration additive, `withdrawal` schema only.
