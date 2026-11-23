# 03: Session required on every endpoint, every-endpoint test, frontend route guard

**Spec:** docs/specs/01-account-access.md (Grill Decisions override the body)
**Plan:** docs/plans/01-account-access/plan.md ("Shared contract for tickets 01–06" is binding)

**What to build:** Every `/api/v1` endpoint outside the public allowlist refuses a request without a live session with an RFC 9457 401 "Authentication required.", with the same body whether the session is missing, unknown or expired. Protection is the default: routers mounted on `api_v1` get `require_session` without opting in. One API test walks every operation in the generated OpenAPI document and proves it. In the frontend, every page except `/login` and `/register` requires a session. A direct visit without one goes to `/login?redirect=<path>`; a 401 from any API call during use goes to `/login?redirect=<path>&expired=1`.

**Blocked by:** 02

**Status:** open

- [ ] `require_session` dependency in `app/identity/adapters/inbound/http.py`, calling `AuthenticateSession`. The `api_v1` router in `app_factory` carries it; `system_router`, `getSession` and `logOut` move onto `api_v1`; a `PUBLIC_OPERATIONS` constant sits beside the public router (Grill Decision 9)
- [ ] 401 problem body as in Grill Decision 10; an unauthenticated call is logged as `auth.session_expired` only when a cookie was presented
- [ ] Every-endpoint test `backend/tests/identity/test_every_endpoint.py`: builds the app, reads its OpenAPI operations (path and method), fills path parameters with placeholder values, sends each without a cookie, and expects a 401 problem for every operation not in `PUBLIC_OPERATIONS`. It also asserts that each `PUBLIC_OPERATIONS` entry exists (no stale allowlist) and that the health probes stay unauthenticated and absent from `openapi.json`
- [ ] Planted check: a test router added to `api_v1` in a test app is refused without a session (protection needs no opt-in)
- [ ] Existing tests that call `/api/v1/system/status` log in first, through a `logged_in_client` fixture in `backend/tests/conftest.py` that later specs reuse
- [ ] Frontend route guard: an authenticated parent route whose `beforeLoad` checks `getSession` (through the TanStack Query cache) and redirects; a `QueryCache`/`MutationCache` 401 handler that redirects with `expired=1` and the current path. `make codegen` committed if the API changed
- [ ] The existing smoke e2e logs in first (registering on a fresh stack), so `make gate` stays green
- [ ] Tests, seam 3 (Vitest): the guard redirects without a session; a 401 during use redirects with `expired=1` and the path; `/login` and `/register` render without a session
- [ ] Doc-writer: manual note that every page needs a session and what the expiry notice means; an ADR "Endpoints are protected by default" (one router with the session dependency, the allowlist, the every-endpoint test)
