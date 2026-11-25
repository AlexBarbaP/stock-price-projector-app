# 08 Taxation backend tidy (cleanup)

Leftovers from `.backlog/07/leftovers.jsonl` (n = line number): n1, n2, n4, n7 and n9. Read each item there for its full text.

## Acceptance criteria

- n1: a deleted or non-trade Transaction writes a zero-share marker row, so a late, older trade event cannot insert a movement. Alternatively, remove the dead branch and record why.
  - Add a test through the real dispatcher, including two imports in one batch.
  - A buy or sell without a Symbol or quantity raises an error, so it shows up as a dead letter instead of being dropped.
- n2:
  - GET returns rates at the scale they were sent; normalise both directions.
  - The allowance is quantised to 2 dp in responses (ADR 0004).
  - The domain caps decimal places, so Postgres never rounds silently.
- n4:
  - Replace the stringly-typed `**_tax_figures` splat with a typed structure.
  - Document or test that line values can differ from the total by a cent.
  - Stop importing test helpers across test modules.
  - Remove the duplicated year check.
- n7: run the projection-versus-Portfolio Hypothesis property against the Postgres repository as well.
- n9:
  - Add a Postgres test for `first_year` where the earliest movement is a tombstone.
  - Rename `s, x` in `symbol_names.py`.
- `make check` is green, and the OpenAPI client is regenerated if any schema changes.
