---
id: "90"
title: Smoke spec
depends_on: []
prd_refs: []
modules: [tooling]
---
# 90. Smoke spec

> Fixture for the supervised smoke `/build` (spec 00e). Not a real spec; copy it into a throwaway clone only.

## Goal

Four trivial tasks that exercise the build loop: a plain task, a task that depends on it, a `ui` task and a `schema` task with an additive migration only.

## Scope

- A text note file under `docs/smoke/`.
- A second note that links to the first.
- A badge text in the frontend, shown on a placeholder page.
- A nullable column added by one Alembic migration.

## Acceptance criteria

- Every task lands on `main` through the queue with `make check` green.
- No hard stop is raised: the migration only adds a nullable column and no dependency or host is added.
- At most one `ui` and one `schema` task run at the same time.
