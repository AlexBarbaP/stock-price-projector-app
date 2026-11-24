# 11 Notifications backend hardening (cleanup)

Leftovers 8, 9, 10, 18, 19, 20, 24, 25, 26 from `python3 scripts/backlog_report.py leftovers 02`. ADRs 0025, 0026; milestone review `.backlog/02/reviews/M2.md` (O1, O2, O3, O7).

## Acceptance criteria

- `NotificationRepository.save` uses guarded atomic SQL: `read_at = COALESCE(read_at, :read_at)` and `occurrences = occurrences + :delta` (or row locks on load), so concurrent reports never lose an increment and a later mark-read never moves the first read time. DB-backed tests: a report against a read notification keeps `read_at`; two concurrent reports both count.
- Concurrent first reports of one fingerprint create one notification (advisory transaction lock on the fingerprint, or a unique key); test it. Update ADR 0025's accepted-race note (doc step).
- The in-memory fake's `save` stores a copy, so a use case that forgets `save` fails its unit test.
- The error reporter is not a module global shared across app instances (held on the app, or reset per app), and its fallback reference is produced by the caller and logged, not invented inside the use case; test the `problems.py` fallback branch over HTTP.
- `LinkScreen` lists only screens a spec defines or the glossary names.
- `short_reference` takes a UUID; the dead-letter test's sixth `run_once` is commented.
- Unit test: `record_occurrence` rejects a time before `created_at`.
- API: `kind`, `severity` and `link.screen` are enums in the OpenAPI schema (`make codegen`); naive cursor timestamps are rejected with 422.
- Glossary "Reference ID" mentions the job run ID (doc step).
- `make check` passes.
