# 04: Module template, seven modules, per-module migrations

**Spec:** docs/specs/00a-walking-skeleton.md (Grill Decision 4)

**What to build:** The seven bounded-context modules generated from one template, each owning its own database schema and migration history, so a fresh database comes up with one command.

**Blocked by:** 02

**Status:** ready-for-agent

- [ ] A small generator produces identical `domain` / `application` / `adapters` layouts with a published-interface placeholder for identity, marketdata, portfolio, taxation, valuation, withdrawal, notifications
- [ ] One Postgres schema per module; one Alembic environment per module with its version table inside its schema; no cross-schema FKs
- [ ] Relationships default to `lazy="raise"` in the shared base
- [ ] `make db-migrate` runs every module's migrations in a fixed order; `make db-seed` runs (seed may be empty)
- [ ] Migration test: fresh container DB → every module schema exists
- [ ] ADR: one schema per module
