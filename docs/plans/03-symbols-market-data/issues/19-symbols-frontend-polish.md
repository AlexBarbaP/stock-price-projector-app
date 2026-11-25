# 19 Symbols, Symbol screen and notifications frontend polish (cleanup)

Leftovers from `.backlog/03/leftovers.jsonl` (n = item number).

## Acceptance criteria

- Symbols page: errorDetail is deduped with lib/problem.ts; one live region; actions as listed (n14). The add-confirmation aria-label no longer overrides its text, and opening refresh results don't override newer list data (n16).
- Market data settings: an empty interval is reported as required; load-failure test (n15).
- Formatters: Intl roundingMode halfEven per ADR 0004, with a 0.125 test and a cached formatter (n17).
- Symbol screen: stale-warning date in Europe/Amsterdam (n48); the echarts chunk import starts on mount (n49); skeleton loading per D00 (n50); the table alternative follows the zoomed range or pages (n51); the toggle has a fixed label with aria-pressed and presets show the selected state (n52); minor items (n53); the chart is not blank after a resize while the table is shown (n68).
- Notifications: an icon for a failed update that does not read as a price fall; a typed link target; a rendered href test (n61).
- `make check` green. Frontend holds no business logic.
