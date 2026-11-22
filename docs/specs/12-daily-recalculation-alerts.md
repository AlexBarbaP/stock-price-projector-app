---
id: "12"
title: Daily recalculation and alerts
depends_on: ["10", "09"]
prd_refs: [F28, F31, F32, F21, F22, F36, A6, A7, A14]
modules: [valuation, withdrawal, notifications, marketdata]
---
# 12 — Daily recalculation and alerts

> Draft synthesised from the PRDs. Not grilled yet (W2). Status and readiness live in docs/BACKLOG.md.

## Problem Statement

After spec 03, the daily job updates prices, but nothing else reacts. Scores and labels go stale until the owner opens a symbol. The withdrawal plan keeps yesterday's limit prices. The owner gets no prompt when a limit price is reached, when an ETF flips from on price to overpriced, or when a new plan month begins. The owner would have to check every ETF by hand every day, which is what the app was meant to stop.

## Solution

The daily job's follow-on work runs through domain events (A7, Architecture PRD "The daily job").

1. When `marketdata` publishes that prices were updated for a trading day, `valuation` recalculates scores and labels for each symbol. It also **precomputes** results and accuracy (F22) for each symbol's suggested period, which fills the hybrid cache from the stack PRD.
2. `withdrawal` recalculates the plan (F28, daily trigger).
3. `notifications` raises in-app notifications (F31) when:
   - a symbol's price reaches the current month's limit price;
   - a symbol's valuation label changes;
   - a new plan month begins.

Every step is idempotent per trading day, so catch-up runs and redelivered events don't double anything.

## User Stories

1. As the owner, I want scores and labels recalculated after every daily price update, so that they're current when I open the app.
2. As the owner, I want the withdrawal plan recalculated after every daily price update, so that limit prices and amounts reflect the latest prices.
3. As the owner, I want a notification when a symbol's price reaches the current month's limit price, so that I know a limit order would fill or can be placed now.
4. As the owner, I want a notification when a symbol's valuation label changes, so that I notice when an ETF becomes overpriced or underpriced.
5. As the owner, I want a notification when a new plan month begins, so that I'm reminded to check the month's sale.
6. As the owner, I want each notification to link to the relevant screen (Symbol or Withdrawal plan), so that I can act straight away.
7. As the owner, I want each notification to say which symbol, which label change (old → new) or which price and limit, so that I understand it without opening anything.
8. As the owner, I want at most one notification per event per trading day, so that catch-up runs and retries don't spam me.
9. As the owner, I want missed days caught up on startup to produce the recalculations and only the alerts that still matter, so that opening the laptop after a week isn't a flood.
10. As the owner, I want results for each symbol's suggested period precomputed, so that opening a Symbol screen or the Dashboard is instant (F36).
11. As the owner, I want accuracy for the suggested period precomputed too, so that the comparison table loads instantly.
12. As the owner, I want the precomputed results invalidated when I change model parameters or settings, so that I never see stale targets.
13. As the owner, I want Dashboard labels and this month's plan to reflect the latest daily update, so that my first view of the day is current.
14. As the owner, I want a failure in recalculation to create a notification instead of failing silently, so that I know when data is stale (A7 dead letter, A14).
15. As the owner, I want the job's metrics to include the recalculation steps, so that I can see how long the whole daily run takes.
16. As the owner, I want a label-change notification only when the label actually changes, not when the score moves within a label, so that alerts stay meaningful.
17. As the owner, I want the limit-price alert to fire once per symbol per plan month, so that it doesn't repeat every day the price stays above.
18. As the owner, I want the "new plan month" notification on the first daily run of the month, so that it arrives once.

## Implementation Decisions

- **Event chain (A7, outbox from spec 02):**
  1. `marketdata` publishes a prices-updated event per trading day, with the symbols and price date (from spec 03).
  2. `valuation` handles it: it recalculates the score and label for each symbol under the target source, compares with the stored previous label, publishes `ValuationLabelChanged` when it differs, and precomputes the suggested-period cache entries (projections + accuracy for each symbol, suggested period and sell window presets). It then publishes `ValuationsRecalculated`.
  3. `withdrawal` handles `ValuationsRecalculated`: it recalculates the plan (spec 10), publishes `PlanRecalculated`, and publishes `PlanMonthStarted` when the first plan of a new month is calculated.
  4. `notifications` handles `ValuationLabelChanged`, `PlanMonthStarted`, and a limit-price check on `PlanRecalculated` (latest close ≥ the month's limit price for a suggested symbol). It creates notifications.
- **Idempotency:** each handler records its key (handler, trading day, symbol or month) and skips duplicates. Notifications carry a dedup key: label change (symbol, date), limit reached (symbol, plan month), new month (year-month).
- **Catch-up:** when spec 03's catch-up runs several days, recalculation still runs per day, which keeps labels per day. But only the latest day's limit-price and label-change notifications are raised if the earlier days are older than the latest. Exact rule in the open questions.
- **Stored state:** `valuation` gets a small table of last label and score per symbol (additive, own schema). `withdrawal` stores the month of the last plan. `notifications` stores dedup keys. No cross-schema access (A8).
- **Cache:** precomputed entries use the same key as live entries: (symbol, model, period, window, parameters, last price date). A new price date or parameter change naturally misses old entries. Old entries are pruned.
- **Observability (A14):** daily-job metrics gain recalculation duration, symbols recalculated and failed, and notifications raised. Handler failures follow retry → dead letter → notification (A7).
- **API / UI:** no new screens. Notifications show in the list from spec 02, with links to the Symbol and Withdrawal plan screens. Dashboard tiles read the recalculated data.
- **Schema change:** yes, additive only.

## Testing Decisions

- Good tests check external behaviour: given a prices-updated event, assert the resulting plan, labels and notifications. Never assert on internal calls.
- **Seam 1 (proposed — confirm in grill):** the in-process event chain, tested end to end with a real database. Publish a prices-updated event for fake symbols and fake prices, then assert the notifications created and the plan snapshot stored.
- **Seam 2 (proposed — confirm in grill):** the pure decision rules (label changed? limit reached? new month?) as unit tests with hand-worked cases.
- **Idempotency tests:**
  - delivering the same event twice gives the same state and one notification;
  - running the daily job twice for the same trading day changes nothing;
  - a catch-up over several days raises at most one notification per dedup key.
- **Failure test:** a handler that throws is retried, dead-lettered, and a notification is created.
- **N+1:** the recalculation loads price series in one query per symbol and period. The detector runs on the chain test.
- **Performance:** precompute for the seeded symbols finishes within the job without blocking requests. The per-symbol cost is already bounded by the P1 timing test.

## Acceptance Criteria

- [ ] After a daily price update, scores and labels are recalculated for every symbol, and the plan is recalculated.
- [ ] A label change creates one notification naming the symbol and the old → new label.
- [ ] Price ≥ the current month's limit price creates one notification per symbol per plan month.
- [ ] The first daily run of a month creates one "new plan month" notification.
- [ ] Results and accuracy for each symbol's suggested period are precomputed and served from the cache.
- [ ] Replaying events or rerunning a trading day creates no duplicates. Catch-up doesn't flood notifications.
- [ ] Handler failures end in a dead-letter notification.
- [ ] Daily-job metrics include the recalculation steps.
- [ ] The user manual describes the daily alerts.

## Out of Scope

- The scheduler, catch-up, price update and data-failure notification: spec 03.
- The outbox, dispatcher and notification list: spec 02.
- Email, push or messaging alerts: never (Non-goals).

## Open Questions for the Grill

1. **Catch-up alert rule.** *Recommendation:*
   - recalculate every missed day;
   - raise label-change notifications only for the net change from before the gap to the latest day;
   - raise the limit-price check only on the latest day;
   - raise "new plan month" once if a month boundary was crossed.
2. **Which sell windows to precompute.** *Recommendation:* the presets the UI offers (for example 1M, 3M, 6M, 1Y, 2Y), each with its suggested period, for every symbol.
3. **Limit-price comparison: close or intraday high?** Stored data is daily adjusted closes. *Recommendation:* use the latest daily close ≥ limit, and note that an intraday touch may be missed.
4. **Label change for symbols not held.** *Recommendation:* notify for all added symbols, because the owner watches them on the Dashboard.

## Further Notes

- This spec completes F28 (all three triggers) and F31 (all four notification causes, together with spec 03).
- Keeping each step a separate event handler keeps modules independent (A6), and lets one step fail and retry without redoing the price update.
