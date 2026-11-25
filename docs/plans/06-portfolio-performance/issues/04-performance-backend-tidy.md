# 04 Performance backend tidy (cleanup)

Leftovers from `.backlog/06/leftovers.jsonl` (n = line number). Read each item for its full text.

## Acceptance criteria

- n6: if the first Transaction is dated after the Amsterdam today, the series is not empty. It runs to the first Transaction's date, or the empty state is not shown while holdings list a position; pick one and record the decision. The last point matches the holdings total. Add a test.
- n2:
  - The shown difference equals the rounded value minus the rounded net invested, so they never differ by a cent. Add a test.
  - `DatedTransaction` refuses a buy or sell without a quantity.
  - The shared module-level empty view is immutable or built per call.
  - The inline wiring is tidied.
  - The day-one carry-forward is documented in a code comment; there is no behaviour change.
- n4: `OWNER_ZONE` stops duplicating marketdata's Europe/Amsterdam zone. Use a shared helper within the import rules (shared kernel only via an ADR, so prefer `app/platform` or a portfolio-local alias with a comment), or record why it stays.
- `make check` green.
