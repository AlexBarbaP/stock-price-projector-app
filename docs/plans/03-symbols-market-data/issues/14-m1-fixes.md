# 14 M1 fix-forward: close timing, bounded backfill, daily event per run

Milestone review M1 MUST-FIX items M1-1, M1-2, M1-3 (`.backlog/03/reviews/M1.md`). Spec 03 Grill Decisions 10 and 12; plan shared contract; ADR 0028.

## Acceptance criteria

- **M1-1:** in `marketdata/domain/latest_price.py`, a stored close for day D counts as of D 17:30 Europe/Amsterdam (market close), not D 00:00 UTC; a tie still goes to the quote; data age of a close is measured from that time. Tests: a 10:00 quote on D loses to D's close; a quote after 17:30 on D wins; data age of a close. Record the change of decision 18 with `backlog_report.py decision`.
- **M1-2:** `BackfillPriceHistory` stores only bars up to the latest due trading day (`TradingCalendar` with the settings' job time), the same bound the daily job uses; a Symbol added during trading hours does not store today's unfinished bar, and the next daily run fetches it. Test it.
- **M1-3:** `UpdateDailyPrices` publishes `DailyPricesUpdated` for every succeeded trading-day run, with `symbol_ids` possibly empty, so the newest day of a catch-up always carries `is_latest: true`. Test a catch-up whose newest day has no bar.
- Doc step: glossary "Latest price"/"Data age", ADR 0028 (event per succeeded run), decision note.
- `make check` passes.
