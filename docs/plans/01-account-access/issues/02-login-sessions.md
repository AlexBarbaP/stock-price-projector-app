# 02: Log in and log out with server-side sessions and idle expiry

**Spec:** docs/specs/01-account-access.md (Grill Decisions override the body)
**Plan:** docs/plans/01-account-access/plan.md ("Shared contract for tickets 01–06" is binding)

**What to build:** The owner logs in on the Login screen (D01) with identifier and password. Login creates a fresh `Session`: a 256-bit token from the `TokenGenerator` port, of which the row stores only the SHA-256 hash. The `spp_session` cookie is set `HttpOnly`, `Secure` and `SameSite=Strict`. A wrong identifier or a wrong password gives the same generic "Wrong username or password" error. `GET /auth/session` returns the identifier for a live session and touches it. A session idle for more than 30 minutes is rejected and deleted. `POST /auth/logout` deletes the session and clears the cookie. Expired sessions are purged at every login and at app startup. After login the owner lands on the `redirect` target, or on `/`.

**Blocked by:** 01

**Status:** open

- [ ] Domain: `Session` (token hash, account ID, created-at, last-seen-at) with `is_expired(now, idle_timeout)` (expired when now − last-seen > timeout) and `touch(now)`; `IDLE_TIMEOUT` constant of 30 minutes
- [ ] `app/ports/tokens.py` `TokenGenerator` and its adapter `app/platform/tokens.py` (`secrets.token_urlsafe(32)`). The token is hashed in the application layer by a pure function, not in the domain
- [ ] Use cases: `LogIn` (verifies the password, deletes a session presented with the request, purges expired sessions, creates a new session); `LogOut`; `AuthenticateSession` (validates and touches; returns the account ID or a "no session" result); `PurgeExpiredSessions` (run in the app lifespan at startup)
- [ ] `create_app(settings, clock=None)` Clock override; `Settings.session_idle_timeout_seconds` (default 1,800) passed in by the composition root (Grill Decisions 3 and 8)
- [ ] Migration `0003`: `identity.session` (primary key token hash, account ID, created-at, last-seen-at; index on last-seen-at); no foreign keys across schemas
- [ ] HTTP: `logIn` (public; 204 + cookie; 401 problem "Wrong username or password." for an unknown identifier or a wrong password, with similar timing by verifying against a dummy hash), `logOut` (204, clears the cookie), `getSession`. `make codegen` committed
- [ ] Log events `auth.login_succeeded`, `auth.login_failed`, `auth.logged_out` and `auth.session_expired`; no password, hash, token, token hash or identifier in any log line
- [ ] Frontend: Login screen at `/login` with fields, submitting state, generic error, the notice "Your session expired. Log in again to continue." when `expired=1`, and the `redirect` param honoured (falling back to `/`). `/login` sends the owner to `/register` while registration is open. A temporary log-out button on the existing page (ticket 04 moves it into the shell)
- [ ] Tests, seam 2 (`FixedClock`, fakes): expiry at 29:59 accepted and at 30:01 rejected; touch extends; every login creates a new token; a presented old session is deleted
- [ ] Tests, seam 1 (HTTP, `https://test` base URL, injected `FixedClock`): login sets the cookie with `HttpOnly`, `Secure`, `SameSite=Strict` and an opaque value that is not the stored hash; a wrong password and an unknown identifier give the same 401 body; `getSession` works, then fails after the clock moves 30:01; activity at 29:00 keeps it alive; after logout the old cookie fails; the startup purge removes expired rows; captured logs hold neither the password nor the token
- [ ] Tests, seam 3 (Vitest): Login error, expired notice, redirect handling
- [ ] Doc-writer: glossary entry **Session**; ADR "Server-side sessions" (opaque token hashed at rest, idle timeout constant, fresh session at login, cleanup, cookie flags, what spec 99 adds); manual: logging in and out
