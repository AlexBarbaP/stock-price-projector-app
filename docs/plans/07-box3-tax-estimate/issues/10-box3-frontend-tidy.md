# 10 Settings rates and Box 3 view frontend tidy (cleanup)

Leftovers from `.backlog/07/leftovers.jsonl` (n is the line number): n12, n13, n14, n15, n16 and n17.

## Acceptance criteria

- Settings:
  - "Add year" on a year that already exists warns or opens that year's row instead of silently overwriting it, and no stale row is left (n12).
  - The allocation field shows a "50" placeholder when there is a partner (n12).
  - A local error clears on edit (n13).
  - Row messages show readable field labels, not raw names (n13).
  - Error ids stay unique (n13).
  - The example values are not the real 2024 figures (n13).
- Percentages use one separator, the D00 decimal comma, in both screens and the manual. The Settings allowance shows formatted, not raw "57000.00" (n15).
- Box 3 view:
  - While a new year loads, the previous year's figures don't show as current (n14).
  - Duplicated invalidation and label code is shared, and the "Estimate" assertion is strengthened (n14).
  - When a price is missing, the rates used and the "Edit rates" link stay visible, with no tax shown (n16).
- `/box3?year=` is capped at next year, like the API (n17).
- The manual's no-rates wording matches the screen (n17, doc step).
- `make check` green. The frontend holds no business logic.
