# 04: Add a nullable column in one migration

**Spec:** docs/specs/90-smoke.md

**What to build:** One Alembic migration in an existing module that adds a nullable text column with `op.add_column`. The downgrade drops it. Nothing is rewritten or backfilled.

**Blocked by:** none

**Status:** open

- [ ] The migration adds a nullable column only
- [ ] `make check` passes
