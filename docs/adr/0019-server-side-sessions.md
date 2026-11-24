# 0019. Server-side sessions

- **Status:** accepted
- **Date:** 2026-11-23

## Context

Spec 01 needs login, logout and an idle expiry of 30 minutes (PRD F3, S2). A leaked database or log must not hand out a live login, and the cookie must not be usable by scripts or other sites. Grill decisions 3, 4, 7 and 13 of spec 01 fix the shape; this ADR records it. Ticket 02 builds it.

## Decision

- **Opaque token, hashed at rest.** Login takes a 256-bit token from the `TokenGenerator` port (`app/ports/tokens.py`; adapter `secrets.token_urlsafe(32)` in `app/platform/tokens.py`). It is not a UUIDv7, which is time-ordered and partly predictable. The `identity.session` row stores only the SHA-256 hash of the token, as its primary key. The hashing is a pure function in the application layer, not in the domain. The row also holds the account ID (no foreign key; one schema per module, ADR 0005), a created-at time and a last-seen-at time, with an index on last-seen-at for cleanup.
- **Cookie.** `spp_session`, path `/`, `HttpOnly`, `Secure`, `SameSite=Strict`, with no `Max-Age`. The browser may forget it on close; the server alone decides when a session ends.
- **Idle timeout is a domain constant.** `IDLE_TIMEOUT` (30 minutes) lives in the `identity` domain. `Session.is_expired(now, idle_timeout)` is true when now minus last-seen is greater than the timeout, so 30:00 still passes and 30:01 does not. `Settings.session_idle_timeout_seconds` is an override passed in by the composition root, used only by tests. `AuthenticateSession` touches a live session (it writes, so it is a command); an expired one is deleted.
- **Fresh session at every login.** A successful login creates a new token and row. A session presented with the login request is deleted first. A failed login changes nothing: the owner stays logged in on a wrong password. A wrong password and an unknown identifier give the same 401 "Wrong username or password.", and the unknown identifier verifies against a dummy hash made by the password hasher, so timing is similar.
- **Cleanup.** Expired sessions are purged at every successful login and at app startup (`PurgeExpiredSessions` in the lifespan). A database failure during the startup purge is logged as a warning (error type only) and the app still starts.
- **Rejection must commit.** ~~`getSession` returns its 401 problem rather than raising it, so the request transaction (ADR 0018) commits the deletion of the expired row. Any endpoint that rejects an expired session must do the same.~~ *(Superseded by [ADR 0020](0020-endpoints-are-protected-by-default.md); see the update note.)*
- **Logging.** `auth.login_succeeded`, `auth.login_failed`, `auth.logged_out` and `auth.session_expired`, never with a password, hash, token, token hash or identifier.

Left to spec 99: an absolute session timeout, session-ID rotation during a session, lockout and TOTP (H1 to H3). A fresh token at login covers part of H3.

## Consequences

- A stolen database dump holds no usable session; a stolen cookie works until the idle timeout, logout or a password change (ticket 05) ends it.
- Every authenticated request writes one row (the touch). That is fine for one user.
- Expiry and logout take effect on the next request because state is checked server-side every time.
- Tests control time through the Clock port and `create_app(clock=)`, and use an `https://` base URL so the `Secure` cookie is sent back.
- ~~Ticket 03 adds `require_session` on the protected `/api/v1` router and must keep the return-not-raise rule.~~ *(Superseded by [ADR 0020](0020-endpoints-are-protected-by-default.md).)*

## Update (2026-11-23)

Later update: see "Update (2026-11-24)" at the end of this file.

The return-not-raise rule above is superseded by [ADR 0020](0020-endpoints-are-protected-by-default.md). `require_session` runs `AuthenticateSession` in its own committed transaction and raises the 401 `ProblemError`, so the deletion of an expired row still commits. `getSession` raises too. New endpoints get this from the protected `/api/v1` router and must not hand-roll return-not-raise rejections. The rest of this ADR stands.

## Update (2026-11-24)

Spec 01 ticket 08 hardened identity without changing the decisions above.

- Every 401 from the identity adapter (no or expired session, wrong credentials) carries `WWW-Authenticate: Session`, a custom scheme naming the session cookie as the credential (RFC 9110).
- The `PasswordHasher` port is async (`hash`, `verify`, `dummy_hash`); the Argon2id adapter runs the work in a worker thread so it does not block the event loop.
- `LogIn` verifies credentials before deleting the presented session, so a failed login changes nothing, as stated above.
- Bulk Session deletion in `LogIn` and `ChangePassword` is recorded in [ADR 0024](0024-bulk-session-deletion-in-login-and-change-password.md).
