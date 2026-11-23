# 0018. One transaction per request, committed before the response

- **Status:** accepted
- **Date:** 2026-11-23

## Context

Spec 01 ticket 01 is the first module to write to the database over HTTP. A command changes one aggregate (CLAUDE.md), and use cases must not know about commits. If the transaction closed after the response was sent, a client could get a 2xx for data that was not yet durable, or fail to read it in the very next request. A failed commit would also surface after a success status.

## Decision

`app.platform.database.transaction` is a FastAPI dependency that opens one `AsyncSession` and one transaction per request. It commits when the endpoint returns and rolls back when it raises. `DbSession` declares it with `scope="function"`, so the commit or rollback finishes before the response is sent. Use cases never commit. A database-level violation (for example the single-account constraint) is mapped by the inbound adapter to a problem response, so the client sees the 409, not a 2xx.

## Consequences

- Every write endpoint gets atomic, durable-before-reply behaviour without per-use-case code; later modules use `DbSession` the same way.
- One request is one transaction, which fits "one command changes one aggregate". Work that needs several transactions must be split into several commands.
- The behaviour is pinned by `backend/tests/test_transaction.py`; do not change the dependency scope without updating it.
- Password hashing (Argon2id through `pwdlib`, OWASP parameters) is named in the stack PRD and needs no separate ADR.
