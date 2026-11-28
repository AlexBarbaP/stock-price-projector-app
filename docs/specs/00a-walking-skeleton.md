---
id: "00a"
title: Walking skeleton
depends_on: ["P1", "P2", "P3", "P4"]
prd_refs: [A1, A2, A3, A8, A9, A10, A11, A12, A14, A15, Q9, S8, W4]
modules: [tooling, identity, marketdata, portfolio, taxation, valuation, withdrawal, notifications]
---
# 00a — Walking skeleton

> Grilled and approved on 2026-11-22. Decisions are in "Grill Decisions" below. Status and readiness live in docs/BACKLOG.md.

## Problem Statement

Nothing exists yet but four PRDs. Before agents can build any feature, and before the quality gates (00b), guardrails (00c), merge queue (00d) and project skills (00e) have anything to act on, the repository needs a shape: the documents the workflow relies on, a backend laid out as a hexagonal modular monolith, a database with one schema per module, a frontend shell, a typed API contract between them, and one command to run it all on the laptop. If each feature spec invented this structure on its own, the bounded contexts would drift, money would be handled inconsistently, and the architecture tests in 00b would have nothing stable to check.

## Solution

One supervised build that produces a running, empty app and the documents around it:

- The repository layout and the living documents: `docs/specs`, `docs/plans`, `docs/adr` (with an index and a template), `docs/manual`, `docs/GLOSSARY.md` and `docs/context-map.md`, plus a baseline of agent instructions.
- A FastAPI backend with all seven bounded-context modules (`identity`, `marketdata`, `portfolio`, `taxation`, `valuation`, `withdrawal`, `notifications`), each generated from one module template with `domain` / `application` / `adapters` layers and no behaviour yet.
- The shared kernel (Money, Currency, ISIN, SymbolId, DateRange, the Clock port, plus the ID generator port) and the rounding policy, both recorded as ADRs.
- PostgreSQL 18 with one schema per module, each with its own Alembic migration history.
- Liveness and readiness endpoints, structured JSON logs with a correlation ID per request.
- A code-first OpenAPI 3.1 description committed as `openapi.json`, and a TypeScript client generated from it.
- A Vite + React + TypeScript SPA shell that calls the API through the generated client.
- Docker Compose running db, api and web, driven by `make up`, `make down`, `make dev`, `make codegen`, `make db-migrate`, `make db-seed`, `make db-backup` and `make db-restore`.

When it's done, the owner runs `make up`, opens the browser on `localhost`, and sees the SPA shell report that the backend is ready.

## User Stories

1. As the owner, I want one command (`make up`) to start the database, API and web app, so that I can run the whole app on my laptop without remembering steps.
2. As the owner, I want `make down` to stop the stack cleanly, so that nothing keeps running after I'm done.
3. As the owner, I want `make dev` to run the stack with hot reload for backend and frontend, so that changes show without rebuilding containers.
4. As the owner, I want the app to bind to `localhost` only, so that nobody else on my network can reach it.
5. As the owner, I want Node, Python, PostgreSQL and the package manager versions pinned in the repository, so that my laptop and every worktree stack run the same versions.
6. As the owner, I want a committed `.env.example` and a git-ignored `.env`, so that configuration is documented but secrets never enter the repository.
7. As the owner, I want `make db-backup` to write a compressed database dump to a folder chosen in `.env`, so that my wallet data is on a disk covered by encrypted Time Machine backups (S8).
8. As the owner, I want `make db-restore FILE=…` to restore a dump, so that I can recover after a disk failure or a bad change.
9. As the owner, I want a readiness endpoint that reports whether the database is reachable, so that I can tell at a glance whether the app is healthy.
10. As the owner, I want the SPA shell to show whether the backend is ready, so that I know the frontend, API client and backend are wired end to end.
11. As an agent, I want each of the seven bounded contexts to exist as a module named exactly as in the architecture PRD, so that I never have to decide where a new feature lives.
12. As an agent, I want every module to have the same `domain` / `application` / `adapters` layout from a template, so that I can navigate any module the same way.
13. As an agent, I want a module template I can regenerate from, so that the structure stays uniform if a module is ever added by ADR.
14. As an agent, I want each module to expose one published application interface, so that cross-module calls have exactly one place to go (A6).
15. As an agent, I want the domain layer to have no framework, I/O, clock or randomness, with time coming from a Clock port and IDs from an ID generator port, so that domain logic is deterministic and testable without I/O (A3).
16. As an agent, I want a Money value object holding a decimal amount and an ISO 4217 currency, so that I never store, sum or compare money as binary floating point (A10).
17. As an agent, I want Currency, ISIN, SymbolId and DateRange value objects that reject invalid values at construction, so that invalid states can't be built (A5, A9).
18. As an agent, I want one documented rounding policy for converting model results to money and quantities, so that every boundary rounds the same way (A10).
19. As an agent, I want the shared kernel to hold only the items the architecture PRD lists, so that I know adding anything needs an ADR (A9).
20. As an agent, I want one database schema per module, each with its own migration history, so that a module never reads or writes another module's tables (A8).
21. As an agent, I want `make db-migrate` to apply every module's migrations in a defined order, so that a fresh database comes up with a single command.
22. As an agent, I want `make db-seed` to load a small seed (empty for now, filled by later specs), so that development and the missing-index check (00b) have data to work on.
23. As an agent, I want the API to be resource-oriented REST under `/api/v1`, so that every new endpoint follows the same shape (A12).
24. As an agent, I want errors returned as RFC 9457 problem details from the start, so that every later endpoint inherits consistent error responses (A12).
25. As an agent, I want a shared cursor-pagination shape with a maximum page size, so that every list endpoint is bounded from its first version (A12, P2).
26. As an agent, I want request input validated at the inbound adapter through typed request models, so that the application layer only sees valid commands (A12).
27. As an agent, I want `openapi.json` generated from the backend's typed models and committed, so that every API change shows up in the task diff (A12).
28. As an agent, I want `make codegen` to regenerate both `openapi.json` and the TypeScript client, so that the frontend's types never drift from the backend (A11).
29. As an agent, I want the frontend to call the backend only through the generated client, so that the UI holds no hand-written API types.
30. As an agent, I want the frontend shell already set up with TanStack Router, TanStack Query, Tailwind and shadcn/ui, so that feature specs add screens without choosing libraries.
31. As an agent, I want structured JSON logs with a correlation ID per request, so that I can trace one request through the logs (A14).
32. As an agent, I want a logging rule that secrets and financial values are never logged, so that logs are safe to read and share (A14).
33. As an agent, I want `docs/GLOSSARY.md` seeded with the terms from the functionality PRD's key concepts and the architecture PRD's key concepts, so that I name domain types in the ubiquitous language (A15).
34. As an agent, I want `docs/context-map.md` showing the seven contexts and their planned relationships, so that I know which context publishes and which subscribes (A15).
35. As an agent, I want an ADR template and an ADR index in `docs/adr/`, so that I record decisions in a consistent format the done check (00b) can read (A15).
36. As an agent, I want a user manual skeleton in `docs/manual/` with a map from code areas to manual pages, so that the done check (00b) has something to check user-facing changes against.
37. As an agent, I want baseline agent instructions in the repository (layout, glossary rule, hexagonal rules, money rule, make targets), so that every fresh subagent starts with the project's conventions.
38. As an agent, I want `docs/specs/` and `docs/plans/` to exist, so that `/spec` and `/plan` (00e) have somewhere to write (W4).
39. As an agent, I want `.backlog/`, `.env` and the real-exports folder git-ignored from the first commit, so that leftovers, secrets and real broker data can never be committed (W4, W23, W24).
40. As the owner, I want the accessibility approach (semantic HTML, keyboard navigation, table alternative for charts, no automated gate) recorded as an ADR, so that the choice is explicit (Q9).
41. As the owner, I want ADRs for the main skeleton decisions (modular monolith, hexagonal layout, per-module schemas, shared kernel contents, rounding policy, code-first OpenAPI, accessibility), so that I can skim why the app is shaped this way.
42. As the orchestrator, I want the Compose project name, volume and ports to come from configuration rather than being hard-coded, so that 00d can run one stack per worktree.

## Implementation Decisions

- **Modular monolith (A1).** One backend deployable (FastAPI + Pydantic v2 on Uvicorn) and one web frontend (Vite, React, TypeScript strict). Seven modules named exactly as in the architecture PRD's bounded contexts table.
- **Module template (A2).** Each module has `domain`, `application` (use cases, inbound and outbound ports, the published interface) and `adapters` (inbound: HTTP, scheduler, CLI; outbound: database and others). Dependencies point inward only. The template is a small generator, so the seven modules come out identical. Modules carry no behaviour in this spec, only the empty layers and the published-interface placeholder.
- **Shared kernel (A9, A10).** Money (decimal amount + Currency), Currency (ISO 4217), ISIN (format and check digit), SymbolId, DateRange (start ≤ end), and the Clock port. The ID generator is an application-level port (not shared kernel), producing UUIDv7. All are immutable value objects that validate in their constructors. No binary floats in money types.
- **Rounding policy (A10).** One ADR states the scale and rounding mode for money amounts, prices, share quantities and FX rates, and where model floats convert to decimals. The recommended default is in the open questions.
- **Persistence (A8).** PostgreSQL 18 in Compose. SQLAlchemy 2.0 in typed style. One schema per module; each module owns its own Alembic environment, with its version table inside its own schema. No foreign keys, joins or queries across schemas. `make db-migrate` runs each module's migrations in a fixed order. Relationships default to `lazy="raise"` (the test proving it lands in 00b).
- **API (A12).** Code-first OpenAPI 3.1 generated from typed request and response models, committed as `openapi.json`. Everything under `/api/v1`. A shared problem-details error handler (RFC 9457). A shared cursor-page response shape with a maximum page size. Health endpoints `/health/live` and `/health/ready` (A14) sit at the top level, outside `/api/v1`, unauthenticated, and are not in `openapi.json`. A typed `/api/v1/system/status` resource reports backend and database readiness for the SPA.
- **Frontend (A11).** SPA with TanStack Router and Query, Tailwind + shadcn/ui. The API client is generated from `openapi.json` with `@hey-api/openapi-ts` and its TanStack Query plugin. The shell has one page that shows backend readiness, read from `/api/v1/system/status` through the generated client. No business logic in the UI. Desktop layout only.
- **Observability (A14).** Structured JSON logs; a middleware sets a correlation ID per request (taken from an incoming header or generated) and puts it on every log line. A log filter or convention keeps secrets and financial values out. Job-run correlation IDs and job metrics come with the daily job in 03; the unhandled-error notification comes in 02.
- **Runtime.** Docker Compose with db, api and web services, bound to `localhost`. Compose project name, volume name and ports come from environment so 00d can derive them per worktree. Versions pinned with `.python-version`, `.nvmrc`, `packageManager` and image tags. uv for Python, pnpm for the frontend.
- **Make targets.** `make up`, `make down`, `make dev`, `make codegen`, `make db-migrate`, `make db-seed`, `make db-backup`, `make db-restore FILE=…`. `make check` and `make gate` come in 00b.
- **Backups (S8).** `make db-backup` writes a compressed `pg_dump` to the folder named in `.env`; `make db-restore` restores it. Manual only.
- **Documents (A15, W4).** `docs/specs/`, `docs/plans/`, `docs/adr/` (template + index), `docs/manual/` (skeleton + code-area-to-page map), `docs/GLOSSARY.md`, `docs/context-map.md`. The context map shows the seven contexts and the planned events between them as the PRDs describe (e.g. Portfolio → Taxation, Market Data → Valuation → Withdrawal → Notifications).
- **Agent instructions.** A baseline agent-instructions file covering layout, hexagonal and DDD rules, the glossary rule, the money rule, make targets, conventional commits (Q7 is written fully in 00e) and where specs and plans live.
- **Ignored paths.** `.env`, `.backlog/`, `private/` (real exports live in `private/exports/`), build output, local volumes.
- **ADRs to write.** Modular monolith with hexagonal modules; one schema per module; shared kernel contents; rounding policy; code-first OpenAPI and generated client; accessibility best effort (Q9).

## Testing Decisions

- A good test checks behaviour through a public interface, with expected values from an independent source, never recomputed the way the code computes them.
- **Seams (confirmed in grill):**
  1. **The shared kernel's public constructors and operations.** Unit and property tests: Money addition and comparison stay exact with decimals and refuse mixed currencies; ISIN rejects bad check digits; DateRange rejects start after end; rounding follows the ADR on worked examples.
  2. **The HTTP API of the running backend.** One API test with a real database (testcontainers) hits `/health/*`, `/api/v1/system/status`, an unknown route and a validation error (both return problem details). The cursor-page shape gets a unit test, since no list endpoint exists yet.
  3. **The stack as a whole.** A smoke check that `make up` brings the stack up and the SPA shell shows "ready". The automated browser version of this becomes the Playwright smoke journey in 00b.
- Migrations are tested by running them on an empty container database and checking each module schema exists.
- `make codegen` is tested by regenerating and checking there's no diff against the committed `openapi.json` and client.
- Prior art: none; this spec sets it. Architecture tests, coverage thresholds and the N+1 detector come in 00b.

## Acceptance Criteria

- [ ] `make up` starts db, api and web on `localhost`; `make down` stops them.
- [ ] `make dev` runs the stack with hot reload for backend and frontend.
- [ ] The SPA shell, using the generated client, shows that the backend is ready. (Spec 14: the "System status" line is no longer shown on the Dashboard; the design has none.)
- [ ] `/api/v1/system/status` is in `openapi.json` and reports backend and database readiness.
- [ ] Liveness returns OK whenever the process runs; readiness fails when the database is unreachable.
- [ ] All seven modules exist with identical `domain` / `application` / `adapters` layers, produced by the module template.
- [ ] The shared kernel holds exactly Money, Currency, ISIN, SymbolId, DateRange and the Clock port (plus the ID generator port), each validating on construction, with unit and property tests passing.
- [ ] Money uses decimal amounts; no binary float appears in any money type.
- [ ] Each module has its own Postgres schema and Alembic history; `make db-migrate` builds a fresh database.
- [ ] `make db-seed` runs (seed may be empty).
- [ ] `make db-backup` writes a compressed dump to the `.env` folder; `make db-restore FILE=…` restores it into an empty database.
- [ ] Unknown routes and validation errors return RFC 9457 problem details.
- [ ] `openapi.json` is generated from typed models and committed; `make codegen` regenerates it and the TS client with no diff on a clean tree.
- [ ] Every request logs structured JSON with a correlation ID; no secret or financial value appears in the logs.
- [ ] Versions are pinned via `.python-version`, `.nvmrc`, `packageManager` and Compose image tags.
- [ ] Compose project name, volume and ports are configurable through the environment.
- [ ] `.env`, `.backlog/` and `private/` (real exports in `private/exports/`) are git-ignored; `.env.example` is committed.
- [ ] `docs/specs/`, `docs/plans/`, `docs/adr/` (template + index), `docs/manual/` (skeleton + code-area map), `docs/GLOSSARY.md` and `docs/context-map.md` exist.
- [ ] ADRs exist for: modular monolith + hexagonal, per-module schemas, shared kernel, rounding policy, code-first OpenAPI, accessibility (Q9).
- [ ] Baseline agent instructions are committed.

## Out of Scope

- Architecture tests, coverage and mutation thresholds, the N+1 detector, the `lazy="raise"` proof, the missing-index check, Playwright, pre-commit, linters' strict configuration, `make check`, `make gate`, the done check → **00b**.
- Claude Code hooks, sandbox settings, secret-scan hook → **00c** (gitleaks in pre-commit → 00b).
- Per-worktree stacks and slot-derived ports, the merge queue → **00d**.
- Project skills, `.backlog/` structure, the full agent instructions for the flow → **00e**.
- The domain event outbox and the notifications module's behaviour → **02**.
- The daily job scheduler and job metrics → **03**.
- Authentication, the app shell's navigation, Dashboard and Settings shells → **01**.
- Any feature behaviour in the seven modules → **01–12**.

## Grill Decisions

Grilled on 2026-11-22.

1. **Rounding policy.** Money 2 dp, prices 4 dp, share quantities up to 6 dp. Banker's rounding (ROUND_HALF_EVEN) only at the boundary when stored or shown. Model floats are converted to decimals once, at the use-case boundary. Whole shares are enforced by the plan (10), not the type.
2. **ID generator.** An application-level port next to the Clock, not in the shared kernel (A9 stays exact). IDs are UUIDv7.
3. **Health endpoints.** Top-level `/health/live` and `/health/ready`, unauthenticated, excluded from `openapi.json`.
4. **Migration layout.** One Alembic environment per module, each with its version table inside its own schema, run in a fixed order by `make db-migrate`.
5. **Frontend runtime.** `make up` builds the SPA and serves it statically in Compose; `make dev` runs Vite's dev server on the host.
6. **Agent instructions.** `CLAUDE.md` at the repository root.
7. **Glossary seed.** PRD key-concept terms only; each spec's grill adds its own.
8. **SPA readiness.** A typed `/api/v1/system/status` resource in `openapi.json`, read through the generated client. Whether it stays unauthenticated is decided in 01's grill.
9. **Test seams.** Shared kernel (unit + Hypothesis property tests), HTTP API against real Postgres via testcontainers, whole-stack smoke (manual now, Playwright in 00b), plus a migration test and a codegen no-diff check.
10. **Real-exports folder.** `private/exports/`, with `private/` gitignored as a whole. 00c reuses this name.

## Further Notes

- Built supervised and sequentially (W26). It's the first spec, so its grill also confirms the test seams later specs build on.
- The Compose configurability is the only place where 00a prepares for 00d. Don't build slot logic here.
- Keep modules empty: the point is the structure. Every behaviour goes through a later spec so it's grilled.
