---
id: "01"
title: Account and access
depends_on: ["00e", "D01", "D02"]
prd_refs: [F1, F2, F3, F4, F33, F34, F36, S1, S2, S3, A2, A3, A5, A11, A12]
modules: [identity]
---
# 01 — Account and access

> Draft synthesised from the PRDs. Not grilled yet (W2). Status and readiness live in docs/BACKLOG.md.

## Problem Statement

The app holds the owner's full wallet history and withdrawal plans. Even on `localhost`, nothing should be readable without signing in. Today there's no account, no login and no app shell, so no later feature has a protected place to live, and there's no navigation to the screens F33 lists.

## Solution

The `identity` module provides a single account. The first visit shows a Register screen that creates the one account. After that, registration is closed and only Login is offered. Passwords are hashed with Argon2id. Sessions are server-side, carried in an opaque `HttpOnly`, `Secure`, `SameSite=Strict` cookie, and expire after 30 minutes of inactivity. The owner can log out and change the password. Every page and endpoint except login and first-time registration requires a session, and an API test enumerates every endpoint to prove it.

The spec also delivers the authenticated **app shell**: navigation to every F33 screen, an empty **Dashboard** shell that later specs fill with tiles, and a **Settings** shell whose first section is "Change password". Screens owned by later specs appear in the navigation as placeholders until those specs land. E2E journey 1 (register, log in, session expiry) runs at the end.

## User Stories

1. As the owner, I want a Register screen on my very first visit, so that I can create the only account.
2. As the owner, I want to register with an e-mail address or a username plus a password, so that I can use whichever identifier I prefer (F1).
3. As the owner, I want registration to close once my account exists, so that nobody else can create an account (F1).
4. As the owner, I want the Register screen hidden and its endpoint refused once an account exists, so that the closed registration can't be bypassed by calling the API.
5. As the owner, I want my password stored only as an Argon2id hash, so that a leaked database doesn't reveal it (F2, S1).
6. As the owner, I want to log in with my identifier and password, so that I can reach my data (F3).
7. As the owner, I want a clear, generic error on a wrong identifier or password, so that I know the login failed without the app revealing which part was wrong.
8. As the owner, I want to log out, so that the session ends immediately (F3).
9. As the owner, I want my session to expire after 30 minutes without activity, so that a laptop left open doesn't stay signed in (F3, S2).
10. As the owner, I want activity to extend the session, so that I'm not logged out while working.
11. As the owner, I want to be sent to Login with a short message when my session expires, so that I understand why.
12. As the owner, I want to return to the page I was on after logging in again, so that an expiry doesn't lose my place.
13. As the owner, I want to change my password from Settings by giving the current one and a new one, so that I can rotate it (F3).
14. As the owner, I want changing my password to end my other sessions, so that an old session can't outlive the old password.
15. As the owner, I want a minimum password length enforced, so that I don't set a trivially weak password by mistake.
16. As the owner, I want every page except Login and first-time Register to require a session, so that nothing is visible without signing in (F4).
17. As the owner, I want every API endpoint except login, registration and health to refuse requests without a session, so that data can't be fetched directly (F4, S3).
18. As the owner, I want unauthenticated API calls answered with an RFC 9457 problem-details 401, so that the frontend can handle them consistently (A12).
19. As the owner, I want a navigation bar with Dashboard, Wallet, Withdrawal plan, Import, Notifications and Settings, so that I can reach every screen F33 lists.
20. As the owner, I want screens that aren't built yet shown as clearly marked placeholders, so that the shell is complete from the start.
21. As the owner, I want the Dashboard as my landing page after login, so that I start from the overview (F33).
22. As the owner, I want the session cookie to be `HttpOnly`, `Secure` and `SameSite=Strict`, so that scripts and other sites can't use it (S2).
23. As the owner, I want the pages to load in under a second, so that the app feels instant (F36).
24. As the owner, I want the layout built for a desktop browser, so that effort isn't spent on phone layouts (F34).
25. As the owner, I want the session state checked server-side on every request, so that logging out or expiry takes effect immediately.
26. As the owner, I want expired session rows cleaned up, so that the session table doesn't grow forever.
27. As the owner, I want login, logout, registration and password changes logged as structured events without passwords or session IDs, so that I can trace access without leaking secrets (A14).

## Implementation Decisions

- **Module:** `identity` with the usual `domain` / `application` / `adapters` layers (A2). No other module depends on its internals. Other modules don't need the account at all: authentication is enforced in the inbound HTTP adapter.
- **Aggregates:**
  - `Account`: identifier (e-mail or username), password hash, created-at. Invariant: at most one account can exist. The use case checks this through the repository, and a unique constraint backs it up.
  - `Session`: opaque random ID (from the ID-generator port), account ID, created-at, last-seen-at. Expiry is a domain rule: expired when now − last-seen > idle timeout. Time comes from the Clock port (A3).
- **Ports:**
  - Outbound: `AccountRepository`, `SessionRepository`, `PasswordHasher` (Argon2id via `pwdlib` in the adapter, OWASP parameters), Clock, ID generator.
  - Inbound use cases: `RegisterAccount`, `LogIn`, `LogOut`, `ChangePassword`, `AuthenticateSession` (validates and touches a session), `GetRegistrationStatus`.
- **Session handling:** server-side session rows in Postgres in the `identity` schema. The cookie holds only the opaque ID. The idle timeout is 30 minutes (S2). It's a module constant now, not an owner-editable setting (see Open Questions). Session-ID rotation and an absolute timeout are left to spec 99 (H3).
- **Authentication enforcement:** one FastAPI dependency applied to the `/api/v1` router by default, with an explicit allowlist (login, register, registration status, liveness, readiness). New routers are protected without opting in. Protecting by default is what S3 relies on.
- **Domain events:** none are needed by other modules in this spec. (Spec 02 builds the outbox. Identity events aren't required by any PRD requirement.)
- **Schema:** the `identity` schema holds `account` and `session`, with an index on session ID (primary key) and on last-seen for cleanup. It's created by `identity`'s own Alembic migrations (A8).
- **REST endpoints (`/api/v1`):**
  - `GET /auth/registration`: open or closed (public).
  - `POST /auth/register` (public; 409 problem once an account exists).
  - `POST /auth/login` (public) sets the cookie.
  - `POST /auth/logout`.
  - `GET /auth/session`: current account identifier, for the shell.
  - `PUT /auth/password`: current and new password.
  - Errors use RFC 9457 problem details. Request models are validated at the adapter.
- **Expired-session cleanup:** expired sessions are deleted lazily at login, and at app startup.
- **Frontend:**
  - Register and Login screens, and an authenticated layout with navigation to all F33 screens.
  - The Dashboard shell is a tile grid that later specs fill: 02 unread notifications, 04 portfolio value, 08 labels, 10 plan and progress.
  - The Settings shell has sections, and its first section is "Change password". Later specs add their own sections.
  - A route guard redirects to Login on a 401 and remembers the target route. The generated API client is used (A11).
- **Settings owned:** none editable by the owner in this spec.
- **Logging:** auth events are logged as structured JSON with the correlation ID, never with passwords, hashes or session IDs (A14).

## Testing Decisions

- A good test checks behaviour through the public seam (the HTTP API or the use-case interface), not internals.
- **Seams (proposed — confirm in grill):**
  1. The HTTP API (`/api/v1/auth/*` plus a protected sample endpoint) against a real database, as the main seam.
  2. The `identity` application use cases with in-memory fakes and a fixed Clock, for expiry rules.
- **Unit:**
  - Session expiry at 29:59 and 30:01 of idle time, with a fixed Clock.
  - Single-account invariant.
  - Change password requires the correct current password.
  - Password policy.
- **Integration:** Argon2id adapter round-trip (hash, verify, reject wrong password; the hash string identifies argon2id). Repository adapters against the real Postgres container.
- **API:**
  - Register → second register is 409.
  - Login sets a cookie with `HttpOnly`, `Secure` and `SameSite=Strict`.
  - Logout invalidates the cookie.
  - Problem details on 401, 409 and 422.
  - **The every-endpoint test (S3):** walks the generated OpenAPI route list and asserts every route outside the allowlist returns 401 without a session. A new endpoint is covered automatically.
- **E2E (journey 1):** register, log out, log in, reach the Dashboard, then expire the session (by test-only clock control or a short timeout set in the test environment), act, land on Login, log in again and return to the page.
- **Fake data:** test identifiers come from the fake list (W23).

## Acceptance Criteria

- [ ] The first visit with no account shows Register. After registration, Register is never offered and `POST /auth/register` returns a 409 problem.
- [ ] Passwords are stored as Argon2id hashes only. No plain-text password appears in the database or logs.
- [ ] Login, logout and change password work. Changing the password ends other sessions.
- [ ] A session idle for more than 30 minutes is rejected, and activity extends it.
- [ ] The cookie is opaque, `HttpOnly`, `Secure` and `SameSite=Strict`.
- [ ] The API test proves every endpoint outside the allowlist returns 401 without a session.
- [ ] The authenticated shell shows navigation to every F33 screen, with placeholders for screens not yet built. The Dashboard and Settings shells exist, and Settings has Change password.
- [ ] E2E journey 1 passes.
- [ ] `openapi.json` and the TS client are regenerated and committed.
- [ ] Glossary entries for Account and Session are added. An ADR records the session design.

## Out of Scope

- TOTP, lockout, absolute timeout and session-ID rotation (H1–H3) → spec 99.
- Password reset by e-mail: no e-mail exists (Functionality non-goals).
- Several users or roles (Functionality non-goals).
- The Dashboard tiles and Settings sections of other modules → specs 02, 04, 08, 10 and the specs owning each setting.

## Open Questions for the Grill

1. **E-mail or username?** F1 allows either. *Recommendation:* one free-text "identifier" field accepting either, stored case-insensitively.
2. **Minimum password length?** *Recommendation:* 12 characters, no composition rules (in line with NIST guidance).
3. **Is the 30-minute idle timeout an owner setting?** *Recommendation:* no, a constant (S2 fixes it), overridable in the test environment.
4. **Does a successful login rotate any existing session?** H3 asks for rotation before deployment. *Recommendation:* always create a fresh session ID at login now (it costs nothing). This partly covers H3.
5. **Should navigation placeholders be visible or hidden?** *Recommendation:* visible with "coming soon", so the shell matches F33 from day one.

## Further Notes

- Authentication is marked `complex` in the backlog, so its implementer runs on Opus (W12).
- Auth decisions aren't hard stops (agentic workflow PRD risk table). The security tests above are the safety net.
