# 06: Catch-up and failure tests over the whole chain, step metrics, manual and ADR

**Spec:** docs/specs/12-daily-recalculation-alerts.md (Grill Decisions override the body)
**Plan:** docs/plans/12-daily-recalculation-alerts/plan.md ("Contracts with other specs" is binding)

**What to build:** The whole chain proven together, plus its observability and docs. Each step (`valuation`, `withdrawal`, `notifications` handlers of this spec) logs one structured metrics line with the daily job's correlation ID from the event envelope: step, trading day, `is_latest`, duration, symbols recalculated and failed, cache entries written and pruned, notifications raised; no financial values (Grill Decision 17). Chain-level tests at seam 1 starting from spec 03's daily job with the fake provider. Docs by the doc-writer.

**Blocked by:** 05

**Status:** open

- [ ] Seam 1, rerun: running the daily job twice for the same trading day leaves labels, cache, plan snapshots and notifications unchanged.
- [ ] Seam 1, replay: redelivering every event of a run (dispatcher re-sent from the outbox) creates no duplicate notification or snapshot.
- [ ] Seam 1, catch-up: a one-week gap with a label flip and back, a later flip, a month boundary and a limit touch on an early day only produces exactly: one net label notification per changed symbol, one new-month notification, no limit notification.
- [ ] Seam 1, failure: a chain handler forced to fail on every attempt is retried, dead-lettered, and a dead-letter notification exists (spec 02 path); the earlier steps' effects stay committed.
- [ ] Metrics: a captured log of one run holds one line per step with the job correlation ID and the fields above, and none of them holds an amount, price or quantity.
- [ ] The whole-chain drain runs under the N+1 detector.
- [ ] Manual (`docs/manual/`): the daily alerts, when each fires, the catch-up rule, that the limit check uses daily closes (an intraday touch can be missed), and `code-area-map.md` (doc-writer).
- [ ] Context map: `DailyPricesUpdated`, `ValuationsRecalculated`, `ValuationLabelChanged`, `PlanMonthStarted`, `LimitPriceReached` arrows as built (doc-writer).
- [ ] ADR: the daily recalculation chain (per-day trigger with `is_latest`, net-change catch-up rule, dedup keys) added and indexed (doc-writer).
