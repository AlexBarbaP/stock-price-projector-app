# 09 Dispatcher catch-up hardening and tests (cleanup)

Leftovers in `.backlog/07/leftovers.jsonl` (n = line number): n10 and n11.

## Acceptance criteria

- Tests:
  - A dead delivery stays dead after a restart.
  - A failed catch-up (for example, a deadlock between two dispatchers starting together) is retried on the next pass.
  - A handler whose event type never occurs gets no deliveries.
- Catch-up skips publishers that never carry an opted-in event type, so each start does no needless table scan.
- No change to ADR 0041's behaviour. If behaviour changes, the doc step updates the ADR.
- `make check` green.
