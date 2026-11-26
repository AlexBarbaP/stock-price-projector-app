# 12-07 Valuation chain tidy (cleanup)

Built from spec 12 leftovers (`python3 scripts/backlog_report.py leftovers 12`, items n1, n3, n6, n9, n11, n24, n25). Backend, valuation module.

## What to do

- n1 and n24: in a catch-up, the PricesUpdated board refresh (spec 08) stores the latest label first, so the DailyPricesUpdated handler skips earlier days as stale. The models then run twice for the latest day, `ValuationsRecalculated` can carry an empty Symbol list, and `symbols_recalculated` undercounts. Make one handler own the label board on a daily run, so the models run once per day and the count is per day. One way is for the PricesUpdated refresh to skip days the daily chain covers. Keep spec 08's behaviour for non-daily price updates (backfill, import). Add a test.
- n3: a Symbol that fails on the latest day must not be announced from an older stored label. Add a test.
- n6: `SqlLabelBoardReader.read` should select plain columns instead of `LabelBoardRow` ORM entities, the same as 12-02's fix in `get()`.
- n9: a cache hit with the default Consensus target source still runs the accuracy backtests (`project_symbol.py:345-346`). Serve them from the cached result if ADR 0047 allows it; otherwise record a decision.
- n11: a Symbol priced on a catch-up day but not on the latest day is not precomputed. Precompute it at its own last date, or record a decision.
- n25: `cache_entries_written` should count rows actually inserted, as the other counts do. Fix the `step_metrics.py` docstring.

## Acceptance criteria

- Each item is done with a test, or recorded as a decision with its reason.
- tests/daily_chain passes in any order, under the per-pass query budget.
- `make check` passes.
