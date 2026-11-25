# 0036. Import preview use cases sit on the command side

- **Status:** accepted
- **Date:** 2026-11-25

## Context

`ShowImport` (read a preview) must check Import expiry, which is a domain rule on the `Import` aggregate. The architecture tests forbid the query side from importing a repository, and queries read projections. An import is one row and the aggregate refuses actions once expired.

## Decision

`CreateImport`, `ShowImport` and `CancelImport` all live in `application/commands/import_session.py` and load the aggregate through `ImportRepository`. `ShowImport` changes nothing; it sits there so the expiry rule runs in the aggregate and the query-side rule stays unweakened.

## Consequences

- One place and one rule for expiry; no duplicate check in a projection.
- A read use case under `commands/` is an exception, limited to import sessions. Do not copy it for ordinary reads.
- If previews grow heavy, a separate projection may replace it.
