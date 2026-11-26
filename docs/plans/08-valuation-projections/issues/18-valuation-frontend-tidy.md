# 08-18 Valuation frontend tidy (cleanup)

Built from spec 08 leftovers (`python3 scripts/backlog_report.py leftovers 08`, items n8/n32, n9, n33, n34, n39, n40, n43). Frontend, plus a small backend addition for n8.

## What to do

- n8/n32: the Symbol gauge's threshold ticks come from the stored label thresholds. Add the thresholds to the projection response (backend + `make codegen`) and use them in `ValuationSummary`; no hard-coded ±33.
- n39: a shared `ValuationLabelBadge` using the D00 label colour tokens (already in `index.css`), used by the Dashboard tile and the Symbol screen.
- n9: clear the old data age and warnings while recalculating.
- n33: a path-keyed mode in the shared `problemMessages` helper (`lib/problem.ts`) with a unit test; `ValuationSection` uses it instead of its copy; share the stray-fields block with `TaxationSection` if simple.
- n34: settings screen: integer thresholds in the test fixture, decimal-comma case on a fractional field; Monte Carlo weight shown as 0 per D02; add/remove suggested-period steps; clear a field's error when it is edited.
- n40: labels tile: explicit `limit: 100` with a comment; move `ADVICE_NOTICE` to `labels.ts`; fix the skeleton test's trivially passing `waitFor`.
- n43: saving valuation settings invalidates the `listLabels` query.

## Acceptance criteria

- Each item above is done with a Vitest test (or a backend test for n8), or recorded as a decision with its reason.
- `make check` passes; codegen diff committed.
