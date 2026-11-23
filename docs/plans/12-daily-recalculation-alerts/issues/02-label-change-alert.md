# 02: Daily label recalculation, net label change and its notification

**Spec:** docs/specs/12-daily-recalculation-alerts.md (Grill Decisions override the body)
**Plan:** docs/plans/12-daily-recalculation-alerts/plan.md ("Contracts with other specs" is binding)

**What to build:** The first step of the chain end to end, from `DailyPricesUpdated` to a "Valuation label changed" notification.

- `valuation` handles `DailyPricesUpdated` (inbox-idempotent through spec 02's dispatcher; `valuation` adds the event tables with its own migration if it has none): for each listed symbol it computes the target source's score and label for a 1-month window with its suggested period, using closes up to the trading day only (batch series read from 01). It updates the label store (spec 08) with the label, score and price date; a trading day older than the stored price date is ignored (never backwards).
- The label store gains the last announced label (additive migration in `valuation`). On `is_latest`, a pure rule decides the label to announce: none if the current label equals the announced one, none (silent) for a first label, otherwise old = announced, new = current. It publishes `ValuationLabelChanged` (symbol, old label, new label, score, price date) and stores the new announced label in the same transaction. It then publishes `ValuationsRecalculated` (trading day, Symbol IDs, `is_latest`, source `daily`).
- A symbol whose calculation raises is skipped and counted, the rest commit, and the failure is reported through `NotificationsApi.report_unhandled_error(...)` (Grill Decision 16).
- `notifications` handles `ValuationLabelChanged`: `notification` gains an optional `dedup_key` with a unique index (additive migration in `notifications`); `RaiseNotification` with a key that exists is a no-op. The message follows Grill Decision 15, with the symbol name from `marketdata`'s published lookup, and links to the Symbol screen. Add the kind `valuation_label_changed` (severity `info`) to the API enum, run codegen, and give it its icon in the Notifications list (D03), with a Vitest case.
- Remove any `ValuationLabelChanged` publication spec 08 put on live reads (plan inconsistency 2).

**Blocked by:** 01

**Status:** open

- [ ] Seam 2: the label-to-announce rule with hand-worked cases: unchanged label, score moving within a label, A→B, A→B→A across a gap (nothing), A→B→C (one A→C), first label (silent).
- [ ] Seam 1: a `DailyPricesUpdated` for fake symbols whose fake prices flip one label from on price to overpriced creates exactly one notification naming the symbol and "on price → overpriced"; the other symbols create none.
- [ ] Seam 1: delivering the same event twice, and publishing a second event for the same trading day, give one notification (inbox and dedup key).
- [ ] Seam 1: a held and a not-held symbol both raise label notifications (Grill Decision 7).
- [ ] Seam 1: an older trading day delivered after a newer one leaves the stored label at the newer day.
- [ ] Seam 1: a symbol that raises is skipped, the others are stored, and an unexpected-error notification exists.
- [ ] The drain runs under `query_budget()`: series, label rows and names are read in batch, whatever the symbol count.
- [ ] Migrations are additive, one per schema, each in its own module's Alembic environment; no cross-schema reference.
- [ ] Glossary terms for "Announced label" (or the agreed name) and "Valuation label changed" used as written; context map updated (doc-writer).
