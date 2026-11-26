# 11-08 Baseline robustness and tests (cleanup)

Built from spec 11 leftovers (items n5, n6 (tests part), n9, n16). Backend, plus a frontend check for n5.

## What to do

- n16: a sale whose amount rounds to €0.00, which portfolio accepts, makes `GET /withdrawal/baseline` fail for every year (`baseline_inputs.py:19-27`). Handle it: skip or count it, consistent with spec 11's Grill Decisions, and add a test through the API.
- n9: baseline tests for these cases:
  - two closes in one month (the first wins);
  - the period sent to marketdata on later pages;
  - sales after today ignored;
  - sells without a symbol or quantity.
  - The rest of n9's text applies as listed.
- n6 (tests part): rename `test_symbol_b_beats_the_baseline_by_300_euros` to say what it checks, and tighten the euros-sold property to an exact match. The spec-text part of n6 belongs to the close task.
- n5: check that tickets 02 and 05 did these three things, and add a test where one is missing:
  - a Symbol with no closes shows its actual proceeds and "no closes";
  - the totals are labelled as covering compared Symbols only;
  - the current month before its first trading day shows "not yet".

## Acceptance criteria

- Each item is done with a test, or recorded as a decision with its reason.
- `make check` passes, and any codegen diff is committed.
