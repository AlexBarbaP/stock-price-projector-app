# Plan: 01 Account and access

**Spec:** [docs/specs/01-account-access.md](../../specs/01-account-access.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

`scripts/backlog.py` reads the approval line, the **Task graph** table, the **Milestones** table and the **Decision log** table header; their format is fixed by the 00e plan and ADR 0014.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Single account, sessions, protection by default, the app shell with Dashboard and Settings frames, change password, e2e journey 1 | 2050 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | register-account | Register the single account (schema, API, Register screen, D00 tokens) | — | complex | ✓ | ✓ | 450 | M1 |
| 02 | login-sessions | Log in and log out with server-side sessions and idle expiry | 01 | complex | ✓ | ✓ | 550 | M1 |
| 03 | protect-by-default | Session required on every endpoint, every-endpoint test, frontend route guard | 02 | complex | ✓ | | 300 | M1 |
| 04 | app-shell | Authenticated shell: navigation, Dashboard tile grid, Settings sections | 03 | standard | ✓ | | 450 | M1 |
| 05 | change-password | Change password from Settings, ending other sessions | 04 | complex | ✓ | | 250 | M1 |
| 06 | e2e-journey-1 | E2E journey 1: register, log in, session expiry, return to page | 05 | standard | | | 50 | M1 |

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
