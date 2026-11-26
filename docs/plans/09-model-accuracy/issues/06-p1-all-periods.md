# 09-06 P1 holds for every analysis period (fix-forward)

Fix-forward from the spec 09 M1 milestone review (`.backlog/09/reviews/M1.md`, F1 MUST-FIX), plus F2 and F3.

## Problem

`historical_targets/record_high.py` uses its fast single pass only when every evaluation date's trailing period starts on the same day (in practice the Max period). The 3Y/5Y/10Y presets and custom periods go through `_per_slice` (padded-row sorts per date), costing 0.48–0.75 s on a 30-year series. Because the default target source is the consensus with all weights 1.0, its accuracy is recomputed per request (ADR 0047), so even fully cached projections pay it. Measured cold: custom 2001..2020 / 5Y / 50,000 paths 1.27 s; custom 1996-06..2025 / 1W / 10,000 paths 0.78 s; 10Y / 5Y / 50,000 paths 0.87 s. P1 (every page under 1 s, F36) fails; the timing test covers only Max/5Y.

## What to do

- Make the record-high historical targets fast for any trailing period (fixed-length presets and custom ranges), keeping results equal to the live model (the equality tests at 1e-9 stay). Aim for the same order of cost as the Max path.
- If an exact fast method is not feasible within the ticket, fall back to the ADR 0051 option: evaluate the record-high (and only it) on a weekly stride for non-Max periods, record the decision, and keep accuracy semantics documented.
- Extend `backend/tests/valuation/test_projection_timing.py` (F2): add 10Y / 5Y / 50,000 paths and a long custom period (e.g. 1996-06..2025) / 5Y / 50,000 paths, both under 1 s with the existing best-of-N retry scheme, plus the 1W / 10,000 custom case.
- F3: the accuracy info text (frontend `ComparisonTable.tsx` ACCURACY_HELP) says that a negative median error means the fair target was too high.

## Acceptance criteria

- Every P1 case above passes under 1 s; numbers reported.
- Record-high historical targets equal the live model on the existing test periods plus a custom and a 10Y period.
- `make check` passes.
- The doc-writer corrects the "about 45 ms" figure in ADR 0047 and docs/manual/valuation.md, updates ADR 0051's Decision section (F4) and the manual's accuracy text (F3).
