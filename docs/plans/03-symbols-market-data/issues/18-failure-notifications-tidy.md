# 18 Failure notifications tidy and glossary (cleanup)

Leftovers from `.backlog/03/leftovers.jsonl` (n = item number).

## Acceptance criteria

- Glossary has the notification kinds `price_update_failed` and `provider_unavailable` and the link screen `symbols` (n64; CLAUDE.md glossary rule).
- Seam test: Resilience → outbox → dispatcher → notification, on real Postgres (n65).
- Reason codes are published by marketdata's api and used for specific notification text, e.g. `no_history` (n57; builds on ticket 16's enum).
- A backfill failure notification carries a date (n60). Removed Symbols are named as "removed" rather than silently dropped (n55). The retry time is shown in Europe/Amsterdam (n58).
- Tests: a fake MarketdataApi instead of `cast(..., None)` (n56); failure-notification tests run under `query_budget()` (n59).
- Stale text fixed: errors.py:38-40, plus the ADR line through the doc step (n66).
- `make check` green.
