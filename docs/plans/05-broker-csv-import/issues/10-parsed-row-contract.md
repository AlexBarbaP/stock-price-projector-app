# 10 Parsed-row contract: signs, required fields, line numbers (M1 fix-forward)

From milestone review `.backlog/05/reviews/M1.md` B1, N1, N4. It must land before tickets 06-08 (the parsers) start.

## Acceptance criteria

- `ParsedRow` documents its sign convention and the required fields per row kind, matching spec 04's Transaction rules (`backend/src/app/portfolio/domain/transaction.py:56-85`):
  - buy and sell: positive quantity and price, fees >= 0;
  - fee and dividend: amount > 0, fees = 0.

  Parsers convert broker signs (for example DEGIRO's "-2,00" fees) to this convention.
- `ParsedRow.__post_init__` (or a validating factory) refuses a row that breaks the convention. The parser port turns such a refusal into a row error in the preview (spec 05 S7), never into a 409 at confirm. Tests show that a signed fee row becomes a row error and that the preview cannot confirm.
- `ParsedRow` carries the file `line`: 1-based, counted from the file's first line, header included. Refusals and row errors name the line. This replaces the preview-position naming from 05-04 decision 5; update its tests.
- The `BrokerStatementParser` port docstrings state:
  - a leading byte-order mark is tolerated;
  - `parse` never raises; problems become row errors or an unrecognised format;
  - how lines are numbered;
  - DEGIRO fingerprints include the same-day sequence number, so partial fills are not marked as duplicates.
- Closes leftover 02-r1 N2 (required fields per kind).
- `make check` green.
