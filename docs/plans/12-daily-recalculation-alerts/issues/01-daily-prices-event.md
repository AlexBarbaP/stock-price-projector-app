# 01: Daily chain harness and `DailyPricesUpdated` contract check

**Spec:** docs/specs/12-daily-recalculation-alerts.md (Grill Decisions override the body)
**Plan:** docs/plans/12-daily-recalculation-alerts/plan.md ("Contracts with other specs" is binding)

**What to build:** Spec 03 (ticket 07) already publishes `DailyPricesUpdated` (trading day, Symbol IDs updated, `is_latest`, job run ID) once per trading-day run, oldest day first, and its published interface already offers `adjusted_close_series_batch`, `added_symbol_ids` and `symbol_summaries`. This ticket builds nothing in `marketdata`. It adds the shared test harness the rest of this plan uses: run 03's `UpdateDailyPrices` for one or several trading days with the fake provider and a fixed Clock against a real database, then drain spec 02's dispatcher (`Dispatcher.run_once()` until empty). It pins 03's contract as 12 relies on it. If 03 turns out to differ from its plan, raise a hard stop (`python3 scripts/backlog_check.py raise ...`) instead of changing `marketdata` here.

**Blocked by:** None

**Status:** open

- [ ] A harness fixture runs the daily job for N trading days and drains the dispatcher; later tickets in this plan use it.
- [ ] Contract test: a catch-up over three missed days yields three `DailyPricesUpdated`, oldest first, only the last with `is_latest: true`; a rerun of a recorded trading day yields none.
- [ ] Contract test: `adjusted_close_series_batch` and `symbol_summaries` each run one query for any number of Symbol IDs (N+1 detector / `query_budget`).
- [ ] No production code in `marketdata` changes in this ticket.
