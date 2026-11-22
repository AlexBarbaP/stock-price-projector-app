# Technology Stack — PRD

The languages, frameworks, data source and tooling used to build the ETF sell-planning app

Nov 22, 2026 · @Alex

## Summary

This PRD chooses the stack for the app described in the [Functionality PRD](1-functionality-prd.md), built the way the [Agentic Workflow PRD](2-agentic-workflow-prd.md) describes, under the rules of the [Architecture PRD](3-architecture-quality-prd.md). It names the tool behind every gate. Workflow numbers (milestone size, coverage, mutation, timing, allowed hosts) are set only in the Agentic Workflow PRD's Parameters table and aren't repeated here.

In short:

- **Backend:** Python 3.14, FastAPI, numpy/pandas for the models, SQLAlchemy 2.0 + Alembic on PostgreSQL 18. A modular monolith with a hexagonal layout.
- **Frontend:** React + TypeScript SPA built with Vite, TanStack Router and Query, Tailwind + shadcn/ui, Apache ECharts, and an API client generated from OpenAPI.
- **Market data:** Yahoo Finance through `yfinance`, behind one provider interface so it can be replaced.
- **Runtime:** everything in Docker Compose on the owner's laptop. Not deployed for now. Desktop browser only.
- **Workflow:** tasks land on local `main` through the merge queue; no pull requests, no CI, no issue tracker. The owner pushes to a private GitHub repo by hand. `make check` is the fast gate and `make gate` the full gate, both run locally.

## Goals and non-goals

### Goals

1. Build every requirement in the Functionality PRD on one stack that agents can write and check end to end.
2. Satisfy every gate in the Agentic Workflow and Architecture PRDs with a named tool, run locally.
3. Run the whole app with one command on the laptop, and move it unchanged to a server later.
4. Keep the market-data source replaceable without touching domain code.

### Non-goals

- **Deployment.** No server, domain or HTTPS setup for now. Before any deployment, the Architecture PRD's "Before deployment" list (H1–H5) must be done. Compose and the 12-factor config keep a later move to a VPS simple.
- **Phone use.** Out of scope (Functionality PRD non-goals). The app binds to `localhost` only, and no phone layouts are built or tested.
- **CI, pull requests and an issue tracker.** See the Agentic Workflow PRD.
- **Automatic backups.** Backups are manual (`make db-backup`).

## Decisions

### Runtime and versions

| Item | Choice | Why |
| --- | --- | --- |
| Node.js | 26 (LTS line) | Newest LTS. Used for the frontend toolchain only. |
| Python | 3.14 | Newest release with about a year of fixes; 3.15 (Oct 2026) is too new for every numeric wheel. |
| PostgreSQL | 18 | Newest major with about a year of fixes; 19 is too new. |
| Pinning | `.python-version`, `.nvmrc`, `packageManager` in `package.json`, image tags in Compose | Same versions on the laptop and in every worktree stack. Updated by hand. |

### Backend

| Area | Choice | Why |
| --- | --- | --- |
| Web framework | FastAPI + Pydantic v2, served by Uvicorn | Typed request and response models. The OpenAPI description is generated from them (code-first, A12) and committed as `openapi.json`, which drives the TS client. |
| Numerics | numpy, pandas; scipy only where needed | Log-linear fit, the 10,000-path GBM simulation, percentiles, Bollinger, RSI and drawdowns are short vectorised code. Monte Carlo uses a seeded `numpy.random.Generator` so tests can repeat it. |
| Database | PostgreSQL 18 in Docker | Real-database integration tests, `EXPLAIN` for the missing-index check, one container per worktree. |
| Data access | SQLAlchemy 2.0 (typed style) + Alembic | `before_cursor_execute` events drive the N+1 detector. Relationships default to `lazy="raise"`, and a test proves it. Reads project into DTOs. |
| Structure | Modular monolith, hexagonal | One module per bounded context in the Architecture PRD: `identity`, `marketdata`, `portfolio`, `taxation`, `valuation`, `withdrawal`, `notifications`. Each has `domain` / `application` / `adapters`, and holds its own settings. Models are pure functions in `valuation.domain`, free of I/O. **import-linter** contracts are the architecture tests. |
| Daily job | APScheduler inside the API process, plus catch-up | Runs after the European close (default 18:30 Europe/Amsterdam). On startup it runs any missed days, because the laptop is often shut at that time. A job-run table makes it idempotent. |
| Compute | Hybrid cache | The daily job precomputes results and accuracy (F22) for each symbol's suggested period. Any other period or window is computed live and cached, keyed on (symbol, model, period, window, parameters, last price date). |
| Auth | Server-side sessions | Session rows in Postgres, an opaque cookie (`HttpOnly`, `SameSite=Strict`, `Secure`, which works on `localhost`), 30 min idle expiry (S2). Argon2id via `pwdlib`. Registration closes once an account exists (F1). TOTP, lockout and the absolute timeout come with deployment (H1–H3). |
| CSV imports | One parser per broker format (DEGIRO, IBKR) in `portfolio.adapters` | Each parser is tested against sample files. The import runs in a single transaction, so an unreadable file imports nothing (F11). |

### Market data

| Item | Choice |
| --- | --- |
| Source | Yahoo Finance via the `yfinance` library: search (name, ticker, ISIN), daily history with adjusted closes from the first trading day, and a delayed quote. |
| Boundary | One `MarketDataProvider` port in `marketdata.application`, with a single Yahoo adapter. Domain code never imports `yfinance`. |
| Limits | Prices are stored locally and updated once a day. Quotes are refreshed no more often than the configured minimum interval (F8). Requests are throttled and retried with backoff, behind a circuit breaker and a daily request budget (A13). On failure the app falls back to stored data and creates a notification (F9). |
| Tests | Adapter tests replay recorded responses (`pytest-recording` / vcrpy). The sandbox may reach Yahoo only to record new responses. |
| Fallback | If Yahoo breaks or misses a listing: Stooq (free CSV, no ISIN search) for history, OpenFIGI for ISIN → ticker, or paid EODHD (about €20/month). Any of these is a new adapter behind the same port. |

### Frontend

| Area | Choice | Why |
| --- | --- | --- |
| Build | Vite, React, TypeScript strict | A plain SPA. FastAPI owns the API and auth, so no second server layer is needed. |
| Routing and data | TanStack Router (typed routes) + TanStack Query | Changing the period or window recalculates without a reload (F21). Query keys follow the API inputs. |
| UI | Tailwind CSS + shadcn/ui (Radix), TanStack Table | Accessible components that live in the repo, so agents can edit them. Desktop layouts only. |
| Charts | Apache ECharts | One library covers price history with shaded low / fair / high bands, models that can be switched on and off, zoom, the portfolio-vs-invested chart and the valuation gauge. Canvas rendering copes with decades of daily points. |
| API client | Generated from the committed `openapi.json` (`@hey-api/openapi-ts`, with the TanStack Query plugin) | Types never drift. `make codegen` regenerates both `openapi.json` and the client. |

### Tooling

| Area | Choice |
| --- | --- |
| Python | uv (packages and venv), ruff (lint, format, complexity limits and the `S` security rules), pyright strict, pytest, pytest-cov (branch coverage), testcontainers-python (Postgres), Hypothesis (property tests for models and plan rules), mutmut (mutation), import-linter (architecture) |
| Frontend | pnpm, ESLint (with the TanStack Query plugin) + Prettier, Vitest + Testing Library (coverage via `@vitest/coverage-v8`), Playwright (e2e, desktop viewport) |
| Security | gitleaks (secrets, pre-commit hook and fast gate); pip-audit and `pnpm audit` (CVE report in the full gate, never blocking) |
| Secrets | Git-ignored `.env` with a committed `.env.example` |
| Task runner | `make`: one entry point for the owner and the agents |
| Code host | GitHub (private repo). The owner pushes `main` by hand. Agents hold no GitHub write credentials and only read from GitHub. |

### Make targets

| Target | Does |
| --- | --- |
| `make up` / `make down` | Start or stop the Compose stack (db, api, web) |
| `make dev` | The stack with hot reload |
| `make check` | The fast gate the merge queue runs per task: affected tests, lint (with security rules), types, architecture tests, N+1 detector, secret scan, done check |
| `make gate` | The full milestone gate (see below). Writes `gate-report.md` for the milestone report. |
| `make codegen` | Regenerate `openapi.json` and the TS client |
| `make db-migrate` / `make db-seed` | Migrations and the small seed |
| `make db-backup` / `make db-restore FILE=…` | Compressed `pg_dump` to a folder chosen in `.env` (on a Time Machine–covered, encrypted disk), and restore from it |

## How each gate is implemented

The thresholds come from the Agentic Workflow PRD's Parameters table.

| Gate | Implementation |
| --- | --- |
| N+1 detector | A SQLAlchemy `before_cursor_execute` listener normalises SQL to a query shape and fails any test where one shape runs more than the repeat threshold in a request. It is always on in integration and e2e tests. |
| Lazy loading | `lazy="raise"` is the default for relationships, and a test proves that a lazy access raises. |
| Missing index | In `make gate`, a test runs `EXPLAIN (FORMAT JSON)` on every registered query against the small seed and fails when a filter or join column has no index. |
| Projection timing | In `make gate`, a pytest test loads a 30-year fake price series and asserts that a live projection (four models, Max period, longest window, accuracy, longevity Monte Carlo) returns in under 1 s. |
| Architecture | import-linter contracts: modules talk only through their published `application` API, and `domain` imports nothing from `adapters`. |
| Coverage | pytest-cov, one run over unit and integration tests, branch coverage on the whole backend. Vitest line coverage on the frontend. |
| Mutation | mutmut on the milestone's changed Python domain files. |
| E2E | Playwright, desktop viewport, one critical journey per file, run serially: the three journeys of the Architecture PRD. |
| Security | ruff `S` rules in `make check`; gitleaks in pre-commit and `make check`; pip-audit and `pnpm audit` listed in `gate-report.md`. |
| Suppressions | Inline only (`# noqa: …`, `# pragma: no cover`, `// eslint-disable-next-line …`), each with a comment giving the reason. |
| Fake data | A test scans fixtures, seeds and cassettes for the identifier patterns and fails on any value not on the fake list. |
| Done check | A script for the ADR, manual and index rules of the Agentic Workflow PRD. ADRs live in `docs/adr/`, the manual in `docs/manual/`, the glossary in `docs/GLOSSARY.md`. |

## Sandbox, worktrees and merge queue

- **Sandbox:** agents run on the owner's Mac inside Claude Code's sandbox (W21). The network allowlist and permissions are committed in `.claude/settings.json`. The Mac has Docker, uv, pnpm, make and the Playwright browsers installed.
- **Worktree stacks:** each git worktree runs its own Compose project, named after the worktree, with its own Postgres volume and ports derived from a slot number. `make down` in a finished worktree removes its stack.
- **Merge queue and hooks:** local scripts in `tools/`, as described in the Agentic Workflow PRD's "Machinery", built in its rollout order.

## Risks

| Risk | Fallback |
| --- | --- |
| `yfinance` is unofficial: Yahoo can change its endpoints, rate-limit, or miss some UCITS listings or ISIN searches. | Stored history keeps the app working (F9). The provider port allows a swap to Stooq + OpenFIGI or paid EODHD. Try the owner's ISINs early in the first build. |
| Laptop asleep at the daily-job time. | Catch-up on startup. The job is idempotent per trading day. |
| Data loss: the only copy of the wallet is on the laptop and backups are manual. | `make db-backup` to a folder covered by Time Machine. The broker CSVs can be imported again. |
| `make gate` is skipped before a milestone ends. | `/milestone` runs it as part of the milestone, and `/status` shows whether the last full gate passed on the current `main`. Push after a milestone. |
| Three parallel worktree stacks plus mutation runs strain the laptop. | The in-flight limit is a ceiling. Run mutation only in `make gate`. |
| Python 3.14 wheels lag for a dependency. | Pin that dependency, or drop to 3.13 for that release, and record an ADR. |

## Open questions

- [ ] Should the Dashboard warn when the last `make db-backup` is older than N days?
- [ ] When the app is deployed: Tailscale or a public host with TLS (H5)? Phone layouts are revisited at the same time.
