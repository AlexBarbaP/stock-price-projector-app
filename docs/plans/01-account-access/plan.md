# Plan: 01 Account and access

**Spec:** [docs/specs/01-account-access.md](../../specs/01-account-access.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

`scripts/backlog.py` reads the approval line, the **Task graph** table, the **Milestones** table and the **Decision log** table header; their format is fixed by the 00e plan and ADR 0014.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Single account, sessions, protection by default, the app shell with Dashboard and Settings frames, change password, e2e journey 1 | 2050 |
| cleanup | Run-time tasks added during the build | 0 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | register-account | Register the single account (schema, API, Register screen, D00 tokens) | — | complex | ✓ | ✓ | 450 | M1 |
| 02 | login-sessions | Log in and log out with server-side sessions and idle expiry | 01 | complex | ✓ | ✓ | 550 | M1 |
| 03 | protect-by-default | Session required on every endpoint, every-endpoint test, frontend route guard | 02 | complex | ✓ | | 300 | M1 |
| 04 | app-shell | Authenticated shell: navigation, Dashboard tile grid, Settings sections | 03 | standard | ✓ | | 450 | M1 |
| 05 | change-password | Change password from Settings, ending other sessions | 04 | complex | ✓ | | 250 | M1 |
| 06 | e2e-journey-1 | E2E journey 1: register, log in, session expiry, return to page | 05 | standard | | | 50 | M1 |
| 07 | adr-0019-update | ADR 0019 update note (return-not-raise superseded) | — | standard |  |  | 10 | M1 |
| 08 | identity-hardening | Identity backend hardening | — | standard |  |  | 130 | cleanup |
| 09 | backend-test-gaps | Backend test gaps | — | standard |  |  | 80 | cleanup |
| 10 | frontend-auth-shell | Frontend auth and shell fixes | — | standard | ✓ |  | 60 | cleanup |
| 11 | tile-data-signal | Dashboard tile data signal | — | standard | ✓ |  | 40 | cleanup |
| 12 | expiry-notice-on-navigation | Session-expired notice on in-app navigation | — | standard | ✓ |  | 30 | cleanup |

Table rules (machine-read): `ID` two digits, not `00` (docs task) or `99` (closing task); a blocker is in the same or an earlier milestone; `Slug` matches `[a-z0-9][a-z0-9-]*` (the task stack name is `<spec-id>-<ID>-<Slug>`); `Blocked by` is `—` or comma-separated IDs; `Complexity` is `standard` or `complex`; `UI` and `Schema` are `✓` or empty; `Lines` is the estimated changed lines without tests, generated code and docs; `Milestone` names a row of the Milestones table. Tickets are `issues/<ID>-<Slug>.md`.

The graph is a chain: every task touches the frontend and the UI limit allows one UI task in flight, so nothing would run in parallel anyway.

## Shared contract for tickets 01–06

- **Module layout.** `app/identity/domain/` (`Account`, `Session`, `PasswordPolicy`, `IDLE_TIMEOUT`), `application/` (use cases `RegisterAccount`, `GetRegistrationStatus`, `LogIn`, `LogOut`, `AuthenticateSession`, `ChangePassword`, `PurgeExpiredSessions`; outbound ports `AccountRepository`, `SessionRepository`, `PasswordHasher`), `adapters/inbound/http.py` (routers, cookie handling, `require_session`), `adapters/outbound/` (SQLAlchemy repositories, `pwdlib` hasher).
- **Cross-cutting ports.** `app/ports/tokens.py`: `TokenGenerator.new_token() -> str` (adapter `app/platform/tokens.py`, `secrets.token_urlsafe(32)`). Clock from the shared kernel; `create_app(settings, clock=None)` accepts an override (Grill Decision 8).
- **Transactions.** The inbound adapter opens one transaction per request through a `app.platform.database` dependency and hands the session to the repositories; use cases never commit.
- **Cookie.** Name `spp_session`, `Path=/`, `HttpOnly`, `Secure`, `SameSite=Strict`, no `Max-Age` (a browser-session cookie; the server decides expiry). Holds the token; the `identity.session` row holds `sha256(token)`.
- **Routing.** `app/platform/app_factory.py` builds `public_v1` (no dependency) and `api_v1` (`dependencies=[Depends(require_session)]`), both under `/api/v1`. `PUBLIC_OPERATIONS = {"getRegistrationStatus", "registerAccount", "logIn"}` lives next to the public router; the every-endpoint test reads it.
- **Endpoints and operation IDs.** `GET /auth/registration` → `getRegistrationStatus` (`{"open": bool}`); `POST /auth/register` → `registerAccount` (201, sets no cookie; 409 once an account exists); `POST /auth/login` → `logIn` (204 + cookie; 401 "Wrong username or password."); `POST /auth/logout` → `logOut` (204, clears cookie); `GET /auth/session` → `getSession` (`{"identifier": str}`); `PUT /auth/password` → `changePassword` (204; 400 on wrong current password; 422 on policy).
- **Frontend routes.** `/register`, `/login` (public layout); `/` (Dashboard), `/wallet`, `/withdrawal-plan`, `/import`, `/notifications`, `/settings` (authenticated layout). Feature folders `src/features/auth/`, `src/features/shell/`, `src/features/dashboard/`, `src/features/settings/`.
- **Fake credentials.** Tests use identifiers like `owner@example.com` or `owner` and passwords built at runtime or obviously fake; `make check` (gitleaks, fake-identifier scan) must pass.

## Contracts with other specs

What spec 01 publishes; later specs use these names exactly.

| Contract | Where | Used by |
| --- | --- | --- |
| `require_session` FastAPI dependency on the `api_v1` router: any router mounted on `api_v1` is protected with no opt-in | `app/identity/adapters/inbound/http.py`, mounted in `app/platform/app_factory.py` | every later spec (F4, S3) |
| Every-endpoint test walks `openapi.json` operations and expects 401 for any operation outside `PUBLIC_OPERATIONS`; new endpoints are covered automatically | `backend/tests/identity/test_every_endpoint.py` | every later spec |
| `create_app(settings, clock=None)` Clock override and `TokenGenerator` port | `app/platform/app_factory.py`, `app/ports/tokens.py` | 02 (dispatcher tests), 03 (job tests) |
| Navigation registry `navItems` (`{id, label, to, status: "ready" \| "coming-soon"}`); a spec flips its item to `ready` and adds its route | `frontend/src/features/shell/nav.ts`, `frontend/src/router.tsx` | 02 Notifications, 04 Wallet, 05 Import, 10 Withdrawal plan |
| Dashboard tile registry `dashboardTiles` (`{id, order, title, component}`) rendered by `DashboardPage` in a grid, with the first-run empty state when no tile has data | `frontend/src/features/dashboard/tiles.ts` | 02 unread notifications, 04 portfolio value, 08 labels, 10 this month's plan and yearly progress |
| Settings section registry `settingsSections` (`{id, title, order, component}`) with section navigation at `/settings?section=<id>`; section `account` (Change password) first | `frontend/src/features/settings/sections.ts` | 03 market data, 07 taxation, 08 valuation, 10 withdrawal |
| `SettingsSaved` toast and the D00 form-field styles used by Change password | `frontend/src/features/settings/` | specs adding settings sections |
| Playwright helper `ensureLoggedIn(page)` (registers if registration is open, else logs in, with fixed fake credentials) | `frontend/e2e/support/auth.ts` | every later e2e journey (08 journey 2, 10 journey 3) |
| Identity publishes no domain events and exposes no published interface beyond the placeholder `IdentityApi` | `app/identity/application/api.py` | — |

## Spec acceptance coverage

| Spec acceptance criterion | Tickets |
| --- | --- |
| First visit shows Register; afterwards never offered and `POST /auth/register` is a 409 problem | 01, 03 |
| Argon2id hashes only; no plain-text password in the database or logs | 01, 02, 05 |
| Login, logout and change password work; changing the password ends other sessions | 02, 05 |
| A session idle for more than 30 minutes is rejected, and activity extends it | 02 |
| The cookie is opaque, `HttpOnly`, `Secure` and `SameSite=Strict` | 02 |
| The API test proves every endpoint outside the allowlist returns 401 without a session | 03 |
| Shell navigation to every F33 screen with placeholders; Dashboard and Settings shells; Settings has Change password | 04, 05 |
| E2E journey 1 passes | 06 |
| `openapi.json` and the TS client regenerated and committed | 01, 02, 03, 05 |
| Glossary entries for Account and Session; an ADR records the session design | 01, 02 |

## Decisions recorded at planning

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-23 | plan | How is idle expiry exercised end to end when the gate's env file is written by the edit-protected `scripts/gate.sh`? | Short timeout in the gate env; test-only clock endpoint; replay a dead session cookie | Replay a dead session cookie (Grill Decision 15) | No production endpoint for tests and no protected-script edit; the server answers a dead and an expired session identically, and real expiry is proven at the API seam with `FixedClock`. |
| 2026-11-23 | plan | Who applies the D00 design tokens? | A separate design-system task; the first UI ticket | Ticket 01 | No spec owns D00's implementation and 01 is the first UI spec; it is about 60 lines of CSS variables. |
| 2026-11-23 | plan | Does `/api/v1/system/status` stay public? | Public; protected | Protected | The spec allowlist names only login, register, registration status and the health probes; the status card appears only inside the shell. |

## Decision log

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-23 | 01 | The module-generator test compared each committed module tree with the template output exactly, so any real module code fails it. How should it change? | Keep exact equality (no module can grow); check every template file is committed unchanged and allow extra files | Template files must be present and unchanged; modules may add files beside them | identity is the first module with real code; the rule that template output is never hand-edited still holds |
| 2026-11-23 | 01 | How are password-policy and identifier violations reported as a 422? | Duplicate the rules as Pydantic constraints; domain errors mapped by the adapter to a problem with errors[] shaped like framework validation errors | Domain errors mapped to a 422 problem with errors [{loc: [body, field], msg, type}] | One source for the rules (the identity domain); the frontend reads one error shape for both kinds of 422 |
| 2026-11-23 | 01 | Is the identifier trimmed before it is stored? | Store exactly as entered; trim leading and trailing whitespace, keep case | Trim, keep case for display; the normalised copy is trimmed and case-folded | Surrounding whitespace is never meaningful and would make the shown identifier differ from what the owner types at login |
| 2026-11-23 | 01 | What does POST /auth/register return on success, and where does PUBLIC_OPERATIONS live? | 201 with the identifier or 201 empty; PUBLIC_OPERATIONS in app_factory or in the identity HTTP adapter | 201 with no body; PUBLIC_OPERATIONS beside the public auth router in app/identity/adapters/inbound/http.py, holding only the two operations that exist (02 adds logIn) | The contract names no response body; listing only existing operations keeps the allowlist exact |
| 2026-11-23 | 01 | The D00 artifact is not reachable from the build; which token values are used? | Wait for the artifact; derive values from D00's written constraints | Values derived from D00's text: cool neutrals, deep blue-teal primary, status, gain/loss, valuation-label and model-series colours, system UI sans with Inter first, tabular numerals | D00's text fixes the roles and tone; the values are CSS variables, cheap to adjust once the owner compares them with the artifact |
| 2026-11-23 | 01 | On a fresh stack '/' now redirects to Register, which breaks the Playwright smoke test. What changes? | Leave it for ticket 03; register in the smoke test when registration is open | The smoke test registers with fake credentials when it lands on Register | Keeps make gate green now; ticket 03 replaces it with the ensureLoggedIn helper |
| 2026-11-23 | 02 | Where does the dummy hash for an unknown identifier come from? | PasswordHasher.dummy_hash() port method; a constant hash string in the use case; verify(password, None) | PasswordHasher.dummy_hash(), made lazily once by the Argon2id adapter from a random secret | Same parameters as real hashes so timing matches; the use case stays explicit and the fake stays trivial |
| 2026-11-23 | 02 | What happens to the presented session and the purge when a login fails? | Kept (request transaction rolls back on the 401); deleted even on failure | Kept: a failed login changes nothing; the 401 is raised so the transaction rolls back | Grill 4 targets a fresh session at a successful login; a wrong password should not log the owner out of a live session, and the next login or startup purges anyway |
| 2026-11-23 | 02 | How does getSession delete an expired session when a raised 401 rolls the request transaction back? | Return the 401 problem response so the transaction commits; separate transaction; leave it to the purge | Return (not raise) the 401 problem from getSession | The ticket says expired sessions are rejected and deleted; ticket 03's require_session needs the same care |
| 2026-11-23 | 02 | Is AuthenticateSession a command or a query, and how does getSession read the identifier? | Command under commands/ plus a GetCurrentAccount query projection; query that imports the SessionRepository | AuthenticateSession is a command (it touches or deletes); GetCurrentAccount reads the identifier through an AccountIdentifierReader projection | The architecture rule forbids repositories on the query side; touching is a write |
| 2026-11-23 | 02 | Where are the logout and getSession routes mounted before ticket 03 adds require_session? | A session_router on a new api_v1 router in create_app; on the public router | identity session_router mounted on an _api_v1() router; logIn joins PUBLIC_OPERATIONS | Matches the shared contract so ticket 03 only adds the dependency |
| 2026-11-23 | 02 | Should a database failure at startup stop the app when purging expired sessions? | Log auth.session_purge_failed and start; crash | Log a warning with the error type only and start | /health/ready reports the database; every login purges as well |
| 2026-11-23 | 02 | Move the Argon2id hasher off the module-level global (01 leftover)? | Inject via app.state for register and login; leave register on the global | app.state.password_hasher for both, global removed | Login needs the hasher; the caller allowed app.state injection; one wiring pattern |
| 2026-11-23 | 02 | How is the login redirect target checked? | Only app-relative paths (leading single slash), else /; any value | safeRedirect: a path starting with one slash, else / | Prevents an open redirect through a crafted /login?redirect= link |
| 2026-11-23 | 03 | How does require_session raise the 401 without rolling back an expired session's deletion? | Return a problem response (impossible from a router dependency); run AuthenticateSession in its own transaction, committed before raising; leave deletion to the purge | require_session opens its own transaction through app.state.session_factory, commits the touch or deletion, then raises ProblemError(401) | A router dependency cannot return a response; a separate short transaction keeps the deletion durable and the endpoint's request transaction untouched |
| 2026-11-23 | 03 | How can a test mount a router on api_v1 for the planted check? | Make create_app accept extra routers; expose the api_v1 builder | Public api_v1_router(*routers) in app_factory builds /api/v1 with require_session and a documented 401 response; create_app mounts system_router and identity session_router through it, and the planted test mounts its router through the same builder | The test proves the real builder protects any router with no opt-in, without adding test-only parameters to create_app |
| 2026-11-23 | 03 | Which 401s from API calls trigger the expired=1 redirect in the frontend? | Every 401; 401s outside the guard's own session check and outside Login/Register | QueryCache/MutationCache handler skips the guard's getSession check (query meta sessionCheck) and anything on /login or /register; otherwise forgets the cached session and goes to /login?redirect=<href>&expired=1 | A wrong-password 401 on Login and the guard's first check on a direct visit must not show the expiry notice (Grill 16) |
| 2026-11-23 | 03 | Where does the session-check result come from in the route guard, and what happens after Register? | Fetch getSession on every navigation; ensureQueryData through the TanStack Query cache | ensureQueryData (cached session reused across navigations; a 401 during use clears it). Register still navigates to /, which the guard sends to Login since registering starts no session | Ticket asks for the cache; an expired session is caught by the page's own calls; Register behaviour stays unchanged |
| 2026-11-23 | 03 | When is auth.session_expired logged, and does getSession still check the session itself? | Only for EXPIRED; whenever a cookie was presented but no live session | Logged by require_session whenever a cookie was presented and no live session matched; getSession reads the account ID from require_session (FastAPI caches the dependency per request) | Ticket wording; one authentication per request |
| 2026-11-23 | 04 | How does log-out with an expired session avoid two navigations (03 leftover)? | Skip 401 handler for log-out via mutation meta; ignore the 401 in onSettled | LogOutButton passes meta ENDS_SESSION; the cache handler skips it, so onSettled navigates once to /login without the expiry notice | Same mechanism as the guard's sessionCheck meta; an expired session being logged out is not an expiry notice |
| 2026-11-23 | 04 | How does the Dashboard decide 'no tile has data'? | Optional per-tile hasData hook; empty state only for empty registry | Empty state only when the registry is empty; tiles render in Suspense with skeletons | No tile exists yet; the tile contract in the ticket has no data signal, later specs can extend it |
| 2026-11-23 | 04 | Where do the system status and shared FormField go? | Dashboard footer vs Settings; keep FormField in auth vs shared | BackendStatus as a small item at the foot of the Dashboard; FormField moved to src/components for Settings reuse | Ticket allows either place; Settings must not import from the auth feature |
| 2026-11-23 | 05 | ChangePassword changes the Account and also removes other Sessions; does that break one command, one aggregate? | Load and delete each Session aggregate; set-based SessionRepository.delete_all_except(account_id, current) | The command changes only the Account (Account.change_password returns the account with the new hash, saved through AccountRepository.save); the other sessions go through the repository's set-based delete_all_except in the same transaction | Deleting sessions is a cleanup, not a change to a loaded aggregate, as with delete_idle_since; the ticket names this design |
| 2026-11-23 | 05 | What are the changePassword request field names, and in which order are the checks made? | current/new; current_password/new_password; policy before or after verifying the current password | {current_password, new_password}; verify the current password first (400), then the policy on the new one (422); a current password over the policy maximum is refused as wrong without hashing | Explicit names in the generated client; ticket order; the length bound matches LogIn's |
| 2026-11-23 | 05 | Where do the change-password API errors show, and where does problemMessages live now that Settings needs it? | All under the form; 400 on the current field, 422 on the new field, others as a form alert; keep problemMessages in auth or move it | 400 on Current password, 422 on New password, other problems as a form alert; problemMessages moved to src/lib/problem.ts and typed on ProblemDetails \| ValidationProblem | Inline errors next to the field at fault; Settings must not import from the auth feature (decision 04) |
| 2026-11-23 | 06 | make gate cannot build Docker images in the agent sandbox (TLS x509 OSStatus -26276 fetching registry tokens via the proxy). Block 01-06 or land it with the e2e run unverified? | hard-stop 01-06 \| land on make check, owner runs make gate outside sandbox | land on make check, owner runs make gate outside sandbox | Owner asked for unattended progress with recommended defaults; the queue gate (check.sh) passes; e2e verification is deferred to the owner's next make gate and reported at end of run |
| 2026-11-23 | 06 | Spec 01's milestone gate is held only by the sandbox's Docker/TLS limit (all code landed, every other gate step passes). Wait for the owner, or start spec 02 meanwhile? | wait \| start 02 meanwhile and close 01 once the owner's make gate passes | start 02 meanwhile and close 01 once the owner's make gate passes | Owner asked for unattended progress with recommended defaults; spec 02 needs 01's code, which is on main; the outstanding item is an environment verification, not code |
| 2026-11-24 | 08 | Which WWW-Authenticate scheme for 401s, and how does the hasher port go off-loop? | Session scheme or Bearer; async port or sync port with thread wrapper in the use case | WWW-Authenticate: Session; PasswordHasher port methods are async and the adapter uses asyncio.to_thread | Cookie auth has no standard scheme; the port being async keeps the application layer free of threading. |
| 2026-11-24 | 09 | How to enumerate routes when FastAPI wraps included routers privately? | duck-type the wrappers\|test only openapi routes | duck-type original_router/include_context in a test helper | covers include_in_schema=False routes; may break on FastAPI upgrade (test-only) |
| 2026-11-24 | 09 | Run a doc-writer for a tests-only task? | run\|skip | skip | No user-facing, architectural or domain change |
| 2026-11-24 | 11 | Tile data signal shape | onHasData prop callback; useHasData hook per tile | onHasData(boolean) prop callback; unreported counts as has data | Hooks cannot be called in a loop over a mutable registry; a callback keeps the contract simple and tiles can call it from an effect |
| 2026-11-24 | 12 | Docs step for 01-12? | run\|skip | skip | Fix restores behaviour the manual already describes |

## Leftovers

| What | Where | Why | Lines | Schema | Dependency |
| --- | --- | --- | --- | --- | --- |
| First-run state: add D02 'Add a transaction' entry point | frontend/src/features/dashboard/DashboardPage.tsx | Review 04-r1 N4: wallet arrives in spec 04 | 10 |  |  |
| App.test.tsx shares the module-level router and query client across tests; build a fresh router per test | frontend/src/App.test.tsx | Review 10-r1 #1: cache leaks between tests | 15 |  |  |
| 401 interceptor registered as an import side effect of session.ts; make registration explicit | frontend/src/features/auth/session.ts | Review 10-r1 #3 | 10 |  |  |
| LogOutButton: clear the cache in finally if navigation fails | frontend/src/features/auth/LogOutButton.tsx | Review 10-r1 #4 | 3 |  |  |
| Test the repository load path uses Identifier.restore (reverting accounts.py:67 passes all tests); also cover WWW-Authenticate on get_session missing-account 401 | backend/tests/identity/ | Review 08-r1 #1 #2: coverage gaps | 25 |  |  |
| platform/settings.py imports the identity domain for IDLE_TIMEOUT; consider inverting | backend/src/app/platform/settings.py | Review 08-r1 #3: judgement call, contracts pass | 10 |  |  |
| Identifier.restore is public and skips all rules; mark repository-only or make private; save need not rewrite created_at | backend/src/app/identity/domain/, adapters/outbound/accounts.py | Review 08-r1 #4 #5 | 10 |  |  |
| Harden 01-09 tests: race ordering relies on asyncio scheduling (barrier at exists()); walker skips non-APIRoute leaves; stale docstring; camel_case duplicates _operation_id; no-expiry log test lacks its own positive control | backend/tests/identity/, backend/tests/test_transaction.py | Review 09-r1 non-blocking | 30 |  |  |
| Dashboard: spacing between first-run card and tile grid; rename negated empty/noData state; add a test where a tile flips false->true and the empty state hides | frontend/src/features/dashboard/DashboardPage.tsx | Review 11-r1 #2-#4 | 20 |  |  |
| Dashboard first-run test cannot fail; hidden-route test exempts by function name | frontend/src/features/dashboard/, backend/tests/identity/test_every_endpoint.py | Milestone review cleanup optional | 15 |  |  |
| Route guard 401 leaves dead session cached (removeQueries like the other path); test LoginPage plain-text 401; doc comment on isUnauthorized | frontend/src/features/auth/session.ts, LoginPage.tsx | Review 12-r1 non-blocking | 15 |  |  |
