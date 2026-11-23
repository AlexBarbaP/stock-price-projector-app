# 0020. Endpoints are protected by default

- **Status:** accepted
- **Date:** 2026-11-23

## Context

Spec 01 makes the app single-user and login-only: every API call and every page except registering and logging in needs a live session (grill decisions 9 and 10). A new endpoint that forgets its own check would be open. Protection must therefore be the default, not something each route opts into. ADR 0019 defines the session; this ADR records how it is enforced. Ticket 03 builds it.

## Decision

- **One protected router.** `api_v1_router(*routers)` in `app/platform/app_factory.py` builds `/api/v1` with the `require_session` dependency and a documented 401 response (`ProblemDetails`). `create_app` mounts `system_router` and the identity `session_router` (`getSession`, `logOut`) through it. A router mounted there is protected with no opt-in. The routers themselves carry no `/api/v1` prefix.
- **A small public router.** The public routes (`getRegistrationStatus`, `registerAccount`, `logIn`) sit on a separate public `/api/v1` router. `PUBLIC_OPERATIONS`, a frozenset of their operation IDs, lives beside it in `app/identity/adapters/inbound/http.py`. Health probes stay at the top level, unauthenticated and outside `openapi.json`.
- **One 401 body.** A missing, unknown or expired session gives the same RFC 9457 problem, "Authentication required." `auth.session_expired` is logged only when a cookie was presented. `getSession` takes its account ID from `require_session` (FastAPI caches a dependency per request), so a request authenticates once.
- **`require_session` has its own transaction.** ADR 0018 gives each request one transaction, committed before the response. `require_session` departs from that on purpose. It opens a short transaction through `app.state.session_factory`, runs `AuthenticateSession` (which touches a live session or deletes an expired one), commits, and only then raises `ProblemError(401)`. A router dependency cannot return a response, which is how ADR 0019 kept an expired session's deletion durable in `getSession`. Raising from the request's own transaction would roll the deletion back. The separate transaction keeps the touch and the deletion durable and leaves the endpoint's own transaction untouched.
- **Every-endpoint test.** `backend/tests/identity/test_every_endpoint.py` builds the app, walks every operation (path and method) in its OpenAPI document with placeholder path parameters, sends each without a cookie and expects a 401 problem unless the operation is in `PUBLIC_OPERATIONS`. It also fails on a stale allowlist entry and checks that the health probes stay unauthenticated and absent from the document. A planted test router mounted through `api_v1_router` must be refused, which proves protection needs no opt-in.
- **Frontend.** Every page except `/login` and `/register` sits under an authenticated layout route whose `beforeLoad` checks `getSession` through the TanStack Query cache. Without a session the visit goes to `/login?redirect=<path>`. A `QueryCache` and `MutationCache` handler sends any 401 during use to `/login?redirect=<path>&expired=1`, except the guard's own session check and anything on `/login` or `/register`, so a wrong password or a first visit does not show the expiry notice.

## Consequences

- A new router on `api_v1_router` needs no auth code. Adding a public route means adding it to the public router and to `PUBLIC_OPERATIONS`; the every-endpoint test fails on anything else.
- An authenticated request opens two transactions, the session check and the endpoint's own. That is fine for one user.
- Tests that call a protected endpoint log in first through the `logged_in_client` fixture in `backend/tests/conftest.py`.
- Logging out with an already-expired session now returns 401; ticket 04 (app shell) owns the log-out flow and decides how the client treats it.
