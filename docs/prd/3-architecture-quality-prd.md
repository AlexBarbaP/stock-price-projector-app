# Architecture, Quality, Security and Performance — PRD

How the app is structured, tested, secured, measured and reviewed. It names patterns, rules and limits; the stack PRD names the tools that enforce them.

Nov 22, 2026 · @Alex

## Summary

The app is a modular monolith built with domain-driven design and hexagonal (ports and adapters) architecture. Each bounded context is a module with its own pure domain, its own use cases and its own adapters. Modules talk only through published interfaces and domain events.

The design rules are strict; the checks after the code is built are sized for a single-user app. Machines check what catches real bugs: architecture tests, coverage, mutation and property-based tests on the domain, the N+1 detector, a projection timing test, and secret scanning. They run in three tiers on the owner's machine (pre-commit, the merge queue's fast gate per task, the full gate per milestone). There are no pull requests and no CI. Every task gets an independent AI review, and every milestone gets one more.

Security fits an app that runs on the owner's laptop only. A fixed list of hardening steps is required before the app is ever deployed.

This PRD works inside the [agentic workflow PRD](2-agentic-workflow-prd.md). Its numbers (coverage, mutation, timing) come from that PRD's Parameters table.

## Goals and non-goals

### Goals

- Business rules live in one place (the domain), are deterministic, and are testable without I/O.
- Bounded contexts can change independently; a boundary violation fails the build.
- Money is never wrong because of floating-point maths or rounding drift.
- Checks catch the bugs agents actually make, without slowing unattended runs on rules that don't matter for one user.
- Security sized for a single user on `localhost`, with the hardening for deployment listed up front.

### Non-goals

- **Choosing the stack.** Languages, frameworks, database, test runners and scanners are chosen in the stack PRD.
- **Microservices or event sourcing.** Too heavy for a single-user app.
- **A formal accessibility target.** Accessibility is best effort (Q9).
- **Full distributed tracing.** Structured logs and job metrics are enough.
- **CI and pull requests.** All gates run locally; see the agentic workflow PRD.
- **Production-grade verification.** No OWASP ASVS mapping, load tests, web-vitals or bundle-size gates, API fuzzing, or blocking dependency-CVE gate.

## Key concepts

| Term | Meaning |
| --- | --- |
| Bounded context | A part of the domain with its own model and language. Here, one module. |
| Module | One bounded context in code: domain, application and adapters, with a published interface. |
| Port | An interface the application defines: inbound (use cases it offers) or outbound (things it needs, such as a repository or the market-data provider). |
| Adapter | Code that connects a port to the outside world: HTTP, scheduler, database, CSV parser, market-data API. |
| Shared kernel | The few value objects every module may use (A9). |
| Gate | An automated check that blocks a commit, task or milestone when it fails. |
| Suppression | An inline exemption from one check, with a comment giving the reason (Q14). |

## Architecture

### Bounded contexts

| Context | Module | Owns |
| --- | --- | --- |
| Identity & Access | `identity` | The single account, password, sessions. |
| Market Data | `marketdata` | Symbols, price history, quotes, the market-data provider port and its adapter. |
| Portfolio | `portfolio` | Transactions, broker CSV import, holdings, cost, gains, performance. |
| Taxation | `taxation` | Box 3 estimates and the editable rates per year. Split out because the rules are expected to change. |
| Valuation | `valuation` | The four models, analysis periods, sell windows, target prices, valuation score and label, accuracy check. |
| Withdrawal Planning | `withdrawal` | Yearly target, rolling monthly plan, recorded sales, plan history. |
| Notifications | `notifications` | In-app notifications raised by events from the other contexts. |

Settings belong to the module they configure (for example, model weights and thresholds live in `valuation`, the yearly target in `withdrawal`). There is no separate settings module.

The daily job is an inbound scheduler adapter. It calls use cases; the follow-on work (recalculate plans and scores, notify) happens through domain events.

### Requirements

| # | Requirement |
| --- | --- |
| A1 | **Modular monolith.** One backend deployable and one web frontend. Each bounded context above is one module, named as in the table. |
| A2 | **Hexagonal layers per module.** Domain → application (use cases and ports) → adapters (inbound: HTTP, scheduler, CLI; outbound: database, market-data API, CSV parsers). Dependencies point inward only. |
| A3 | **Pure, deterministic domain.** The domain imports no framework, I/O, system clock or randomness. Time comes through a Clock port; IDs through an ID generator port. |
| A4 | **CQRS-lite.** Commands load and change aggregates through repositories. Queries read projections straight from a read adapter into result types, without loading aggregates. |
| A5 | **Aggregate rules.** One command changes one aggregate. Aggregates reference other aggregates by ID only. Invariants are enforced in constructors and methods; invalid states can't be built. No public setters, no anaemic models. |
| A6 | **Module interaction.** Synchronous calls go only through a module's published application interface. Side effects across modules go through domain events. |
| A7 | **Domain events.** Events are written to an outbox in the same transaction as the aggregate change and dispatched in process, at least once. Handlers are idempotent. Failed events are retried with backoff, then dead-lettered, and a dead-lettered event creates a notification. |
| A8 | **Persistence.** One relational database with one schema per module. Each module owns its schema and migrations. No foreign keys, joins or queries across schemas. |
| A9 | **Shared kernel.** Only Money, Currency, ISIN, SymbolId, DateRange and the Clock port. Adding anything needs an ADR. |
| A10 | **Money and numbers.** Money is a value object (decimal amount + ISO 4217 currency). Quantities and FX rates are decimals. No binary floating point where money is stored, summed or compared. Model maths may use floats internally; results are converted at the boundary under one documented rounding policy. |
| A11 | **Thin frontend.** The web UI holds no business logic: it displays data and checks input shape only. All calculations run in the backend domain. The UI uses a typed client generated from the API description. |
| A12 | **API.** Code-first OpenAPI 3.1: the description is generated from the backend's typed request and response models and committed, so every API change shows in the task's diff and is checked by the reviewer. Resource-oriented REST under `/api/v1`. Errors use RFC 9457 problem details. Lists are cursor-paginated with a maximum page size. Input is validated at the inbound adapter. |
| A13 | **Market-data provider.** An anti-corruption layer: the adapter maps provider responses into Market Data domain types behind one port, so the provider can be replaced. Timeouts, retries with backoff and jitter, a circuit breaker, and a daily request budget below the provider's limit. When the provider fails, the app uses stored data (F9). |
| A14 | **Observability.** Structured JSON logs with a correlation ID per request and per job run. Secrets and financial values are never logged. Liveness and readiness endpoints. Daily-job metrics: duration, symbols updated and failed, provider calls used. An unhandled error creates an in-app notification. |
| A15 | **Living DDD documents.** `docs/GLOSSARY.md` holds the ubiquitous language; code uses its terms as written. `docs/context-map.md` shows the contexts, their relationships and the events between them. `docs/adr/` holds one ADR per decision. The done check of the agentic workflow PRD enforces them. |

## Quality

### Test types

| Kind | What it covers | Rules |
| --- | --- | --- |
| Unit | Domain and use cases | In-memory fakes of the ports, hand-written. No I/O. |
| Property-based | Financial maths and model outputs | E.g. holdings never negative after a valid import; gains add up; low ≤ fair ≤ high; score always within −100…+100; Box 3 base consistent with holdings. |
| Integration | Each outbound adapter | Real database in a container. Market-data adapter against recorded responses only, never the live API in tests. Each broker CSV parser against fake sample files: valid formats, an unrecognised format (the whole import fails cleanly), edge cases. |
| API | HTTP endpoints | Whole backend stack with a real database: authentication, validation, status codes, problem details. |
| Architecture | Boundaries | Dependency rule (A2), pure domain (A3), module interaction (A6), no cross-schema access (A8), shared kernel (A9), no floats in money types (A10). |
| Mutation | Backend domain | Proves the tests assert something. |
| End-to-end | Critical journeys, real desktop browser, full stack | One journey per file, run one at a time: (1) register, log in, session expiry; (2) choose period and window, see the four models, targets and label; (3) open the monthly plan, record a sale, see the plan update. |
| Performance | Projection timing (P1) | One test on a 30-year fake price series. |

### Requirements

| # | Requirement |
| --- | --- |
| Q1 | Coverage: backend **80% branch**, in one run over unit and integration tests; frontend **70% line**. |
| Q2 | Mutation testing kills at least **70%** of mutants in changed backend domain code. Gated on each milestone. |
| Q3 | Every test kind in the table above exists from the first domain build, and every architecture rule is a test. |
| Q4 | Test data holds fake people, fake accounts and fake transactions only. A test fails on any value shaped like an e-mail address, IBAN or broker account number that is not on the fake list. |
| Q5 | Strictest type-checker or compiler mode. Linter with zero warnings. Auto-formatter checked. |
| Q6 | Complexity limits, checked by the linter: cyclomatic complexity ≤ 10 per function, function ≤ 50 lines, file ≤ 400 lines. |
| Q7 | Conventional commits, as an instruction to agents. No hook and no generated changelog. |
| Q8 | Domain types and methods use the glossary's terms. Checked by the milestone reviewer (R1). |
| Q9 | Accessibility is best effort: semantic HTML, keyboard navigation, and a table alternative for charts. No automated gate. Recorded as an ADR. |
| Q10 | Pre-commit: format, lint, secret scan. |
| Q11 | Per task (fast gate, in the merge queue): types, affected unit, integration and API tests, architecture tests, lint including its security rules, N+1 detector, secret scan, done check. |
| Q12 | Per milestone (full gate, run locally by `/milestone`): all tests, coverage gates, mutation, end-to-end, the projection timing test, the missing-index check, and a dependency CVE report (listed, never blocking). |
| Q13 | No CI and no nightly runs. Every gate runs on the owner's machine, in the tiers above. |
| Q14 | A check is suppressed only inline, with a comment giving the reason. There is no exceptions register. |

## Performance

| # | Requirement |
| --- | --- |
| P1 | Projection timing: a live projection (all four models for one symbol over the Max period and the longest sell window, the accuracy check, and the longevity Monte Carlo) finishes in under **1 s** on a 30-year fake price series. One test, run at each milestone. |
| P2 | The query rules of the agentic workflow PRD apply: no queries in loops, no lazy loading, every list paginated, every new access path ships with its index. The N+1 detector runs per task; the missing-index check runs per milestone. |

The product target is F36: every page usable in under 1 s.

## Security

Sized for one user on `localhost`. The "Before deployment" list is required before the app is reachable from anywhere but the owner's laptop.

### Now

| # | Requirement |
| --- | --- |
| S1 | Passwords hashed with **Argon2id** using OWASP-recommended parameters (settles F2). |
| S2 | Server-side sessions in an `HttpOnly`, `Secure`, `SameSite=Strict` cookie, expiring after **30 min** of inactivity (settles F3). |
| S3 | Every page and endpoint except login and first-time registration requires a session (F4). An API test checks every endpoint. |
| S4 | Secret scanning in the pre-commit hook and the fast gate. No secret in the repository, ever. |
| S5 | The linter's security rules run in the fast gate, with zero warnings like every other lint rule. |
| S6 | A dependency CVE scan is listed in the milestone report. It never blocks a run. |
| S7 | CSV uploads are parsed strictly and rejected whole on any error. |
| S8 | Backups are plain database dumps. They rely on the laptop's disk encryption (FileVault) and an encrypted Time Machine disk. |

### Before deployment

| # | Requirement |
| --- | --- |
| H1 | **TOTP second factor** with one-time recovery codes, stored hashed. |
| H2 | Lockout with growing delay after **5** failed logins. |
| H3 | A **12 h** absolute session timeout, and the session ID rotated at login. |
| H4 | Strict Content Security Policy without `unsafe-inline`, plus the standard security headers, verified by a test. |
| H5 | TLS 1.2 or later everywhere with HSTS; database and backups encrypted at rest. |

## Code review

| # | Requirement |
| --- | --- |
| R1 | Each milestone gets one AI review report from a fresh reviewer agent that did not build the change, covering **correctness** and **architecture** (DDD and hexagonal fit: aggregate boundaries, ports, events, glossary terms). Its findings become fix-forward tasks. |
| R2 | Each task also gets the two-axis review (standards, spec) of the agentic workflow PRD before it enters the merge queue. |
| R3 | There are no pull requests and no human approver. Tasks land on `main` through the local merge queue. The owner reads the milestone report and pushes `main` by hand after a milestone whose full gate passed. |
| R4 | Review findings follow the review-loop limits of the agentic workflow PRD (W18 there). |

## Success measures

| Measure | Target |
| --- | --- |
| Architecture-test violations on `main` | None |
| Money calculations that differ from a reference calculation by a rounding error | None |
| Milestones completed with a failing gate or without the review report | None |
| Projection timing over 1 s on `main` | None |
| Deployments with any "Before deployment" item missing | None |

## Risks, dependencies and open questions

### Risks

| Risk | Fallback |
| --- | --- |
| Seven modules and an outbox are heavy for one developer. | The structure is generated once by a module template; architecture tests keep it honest. Merge contexts by ADR if one stays trivially small. |
| Mutation testing slows the full gate. | Run it only on the milestone's changed domain code. |
| Taxation needs Portfolio data at every change. | Taxation subscribes to Portfolio events and keeps its own projection of holdings. |
| The provider's rate limits slow the daily job. | The request budget (A13) is tuned after the provider test. |
| Lighter gates let a bug reach `main`. | A review per task, one per milestone, property and mutation tests on the domain, and fix-forward. |
| The app gets deployed before it's hardened. | Deploying is the owner's decision, and H1–H5 are a checklist for it. |

### Dependencies

- The stack PRD: language, framework, database, test runners, mutation and property-based tools, linter security rules, secret and dependency scanners.
- The market-data provider chosen in the stack PRD, for A13's request budget.
- Fake broker CSV samples shaped like the owner's real exports (Q4).

### Open questions

- [x] Which tools enforce each gate? Settled in the stack PRD.
- [x] Where is the app hosted, and how are backups handled? On the owner's laptop for now; plain dumps on encrypted disks (S8).
- [x] Which value shapes besides e-mail, IBAN and broker account numbers count as identifiers for Q4? None for now.
