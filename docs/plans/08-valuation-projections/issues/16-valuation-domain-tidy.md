# 08-16 Valuation domain and model tidy (cleanup)

Built from spec 08 leftovers (`python3 scripts/backlog_report.py leftovers 08`, items n1, n2, n3, n14, n19, n20, n21, n27, n28 and the code part of n12). Read each item there for its location and reason. Backend only; no API change expected.

## What to do

- n1: architecture randomness rule also catches a bare `seed()` after a from-import and legacy `np.random.<dist>` global calls (planted guard cases).
- n2: rename `AnalysisPeriod.range` (shadows the builtin); clearer `ModelResult` error when it has neither targets nor a reason.
- n3, n20, n21: trend channel, technical and record-high test tidies (always-true comparison, weak assertions, tests hidden by the final clamp, Hypothesis with today's close differing from the period's last close, growth out of range for record high); a shared hard-floor / out-of-range helper across the models if it simplifies them.
- n14: trend channel with σ = 0 scores 0 even when today's close is far off the trend. Decide the right behaviour from the spec (a far-off close on a perfect fit should score ±100) and test it.
- n19: one `MAX_PATHS` constant; drop the dead `max(steps, 1)` guard; make the Monte Carlo timing test robust under load.
- n27: remove the unused model `REGISTRY` and its stale docstring; unify the per-model lookup tables.
- n28: `ValuationSettings.min_points` becomes an immutable mapping.
- n12 (code part): round the touch probability with a helper named for probabilities, not prices.

## Acceptance criteria

- Each item above is done or recorded as a decision with its reason.
- `make check` passes; no expected values change except where a fix requires it (state which).
