# 0005. One Postgres schema per module

- **Status:** accepted
- **Date:** 2026-11-22

## Context

Modules are bounded contexts in one modular monolith with one database (ADR 0001, PRD A2, A6, A8). Shared tables would let modules couple through the database, and a single migration history would tie every module's changes together.

## Decision

Each module owns one Postgres schema named after it and one Alembic environment (`app/<module>/migrations/`) whose version table `alembic_version` lives inside that schema. The first revision runs `CREATE SCHEMA IF NOT EXISTS`; `env.py` also creates the schema before Alembic writes its version table. Each module declares tables on its own `module_base("<module>")` (`app.platform.persistence`), so metadata carries the schema. No foreign keys, joins or queries across schemas; modules reference each other by ID only. Relationships come from `app.platform.persistence.relationship`, which defaults to `lazy="raise"`. `python -m app.platform.migrate` runs all environments in a fixed order (identity, marketdata, portfolio, taxation, valuation, withdrawal, notifications); the order is convention, since schemas are independent. Modules are generated from one template (`backend/tools/new_module.py`).

## Consequences

Module boundaries hold at the data layer and a module can be extracted later with its schema. Cross-module reads need the published interface or events, never a join. One backup and one connection pool still serve the whole app. Seven migration histories to run, handled by the single migrate entrypoint. Template changes must be applied to all modules (a test compares committed modules with generator output).
