# 09 Backend test gaps (cleanup)

Leftovers 3, 4, 10, 23 from `python3 scripts/backlog_report.py leftovers 01`. Tests only; no production change unless a test exposes a bug.

## Acceptance criteria

- A truly concurrent second registration (two requests racing) yields exactly one account and one 409.
- When an endpoint raises (for example a 409), the rollback completes before the response is sent (`backend/tests/test_transaction.py`).
- A 401 for a request with no session cookie logs no `auth.session_expired` event.
- The every-endpoint protection test also walks `app.routes`, so routes with `include_in_schema=False` are covered (health routes stay exempt by name).
- `make check` passes.
