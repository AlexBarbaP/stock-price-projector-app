# 05: Limit-price check on the latest day and its notification

**Spec:** docs/specs/12-daily-recalculation-alerts.md (Grill Decisions override the body)
**Plan:** docs/plans/12-daily-recalculation-alerts/plan.md ("Contracts with other specs" is binding)

**What to build:** The last alert of the chain end to end. In 04's `ValuationsRecalculated` handler, on `is_latest` only and after the plan is recalculated, `withdrawal` reads the latest close for the current month's suggested symbols in one call to `marketdata`'s published interface. A pure rule (close ≥ limit price, Decimal, equal counts) decides per suggested sale; for each hit it publishes `LimitPriceReached` (symbol, plan month, close, limit price, price date). `notifications` handles it with dedup key `limit:<symbol>:<YYYY-MM>`, so it fires once per symbol per plan month however many days the close stays above; text per Grill Decision 15 with the symbol name from `marketdata`'s lookup, link to the Withdrawal plan (Grill Decisions 3, 6, 12). Add the kind `limit_price_reached` (severity `info`, styled as actionable per D03) to the API enum, run codegen, and give it its icon in the Notifications list, with a Vitest case.

**Blocked by:** 04

**Status:** open

- [ ] Seam 2: limit rule with hand-worked cases: close below, equal, above; a month with no suggested sale; Decimal comparison (no float).
- [ ] Seam 1: a latest-day close above the month's limit for one suggested symbol creates exactly one "Limit price reached" notification with close and limit; a symbol not suggested this month creates none.
- [ ] Seam 1: the next trading day still above the limit adds no notification; the first day of the next plan month above its new limit adds one.
- [ ] Seam 1: in a catch-up where only an earlier day closed above the limit, no notification (latest day only).
- [ ] Seam 1: the same event delivered twice gives one notification.
- [ ] Latest closes and names are read in batch (N+1 detector on the drain); no price or amount appears in any log line.
