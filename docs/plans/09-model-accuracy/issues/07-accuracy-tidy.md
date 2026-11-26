# 09-07 Accuracy tidy (cleanup)

Built from spec 09 leftovers (`python3 scripts/backlog_report.py leftovers 09`, items n4, n8, n11). Small; backend tests and frontend.

## What to do

- n4: trend-channel backtest score drift on long, very low-volatility series (cumulative sums from the series start) — reduce it if cheap (the blocked residual subtraction from 09-04 may already bound it; measure and either fix or document the bound in a test); remove the duplicated `Values` alias in `historical_targets/common.py`; add a test that the record-high single-pass and sliding paths agree.
- n8: accuracy column tidy — one shared percent formatter instead of `formatRatio`/`formatSignedRatio` duplicates; consistent percent spacing within the comparison table (follow D00); the info tooltip reachable by keyboard and touch (not only `title`); the reason shown once for technical on long windows; tighten the journey-2 regex so "n/a" everywhere would fail.
- n11: rename the short-custom-period equality test to say it samples dates.

## Acceptance criteria

- Each item done with a test, or recorded as a decision with its reason.
- `make check` passes; `MARKET_DATA_PROVIDER=fake make gate` passes if the journey changed.
