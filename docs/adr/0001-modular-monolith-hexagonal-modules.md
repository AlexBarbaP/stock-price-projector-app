# 0001. Modular monolith with hexagonal modules

- **Status:** accepted
- **Date:** 2026-11-22

## Context

The app is built by AI agents for one user on one laptop. Business rules must live in one place and stay testable without I/O (A3). Bounded contexts must be able to change independently, and a boundary violation must fail the build (A1, A2, A6). Microservices and event sourcing are too heavy for this app.

## Decision

The backend is one deployable (a modular monolith) with one module per bounded context, named exactly as in the architecture PRD:

- `identity`
- `marketdata`
- `portfolio`
- `taxation`
- `valuation`
- `withdrawal`
- `notifications`

Each module has three layers, and dependencies point inward only:

- `domain`: pure, deterministic business rules. No framework, I/O, system clock or randomness.
- `application`: use cases, inbound and outbound ports, and the module's published interface.
- `adapters`: inbound (HTTP, scheduler, CLI) and outbound (database, market-data API, CSV parsers).

Modules call each other only through a published application interface. Side effects across modules go through domain events. A module template generates the layout so all seven modules are identical. The frontend is a separate SPA that holds no business logic.

Settings belong to the module they configure; there is no settings module. Merging or adding a context needs a new ADR.

## Consequences

- Any agent can navigate any module the same way and never has to decide where a feature lives.
- Boundaries become architecture tests in spec 00b (dependency rule, pure domain, no cross-module imports, no cross-schema access).
- Cross-module reads need a published interface or a local projection fed by events, which costs some extra code.
- Seven small modules carry structural overhead; the template and the architecture tests keep that cost low.
