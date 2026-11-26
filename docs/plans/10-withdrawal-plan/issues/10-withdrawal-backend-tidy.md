# 10-10 Withdrawal backend tidy (cleanup)

Built from spec 10 leftovers (`python3 scripts/backlog_report.py leftovers 10`, items n4, n6, n9, n10, n11, n14). Backend; small API addition for n6 (run `make codegen`).

## What to do

- n4: NothingToSellReason edge order — with the target already reached and no valuation, say `target-reached`; a remainder that rounds to €0.00 must not say `scaled-to-zero` or `portfolio-underpriced`. Tests for both.
- n6: `GET /withdrawal/plan/history?year=` reads an earlier year's snapshots (default: current year), cursor pagination unchanged.
- n10: read the Withdrawal year once per recalculation; pass a narrow port instead of a raw savepoint callable into the application layer; `OversellProblem` reuses portfolio's `NegativeHoldingProblem` schema name if the published API allows, else document why not; make the sale snapshot's trigger label deterministic (`sale-recorded` vs `transactions-changed`) or document the race.
- n11: when a batch handler fails during catch-up, the dispatcher retries each event alone (up to 100 recalculations and 100 dead letters for one cause). Make the per-event fallback bounded (e.g. retry the batch once, then dead-letter the batch with one notification) without breaking ADR 0041 semantics for other modules; tests in backend/tests/events/.
- n14: move `summary.progress` from the HTTP adapter into the application result.
- n9 (docs, for the doc-writer): ADR 0050 update (events published, multiplier check in ValuationScaling, 2 dp in the domain); two stale context-map rows.

## Acceptance criteria

- Each item done with a test, or recorded as a decision with its reason.
- `make check` passes; codegen diff committed.
