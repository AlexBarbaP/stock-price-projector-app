# 04: Add a table with a nullable column in one migration

**Spec:** docs/specs/90-smoke.md

**What to build:** One new Alembic migration `0002_create_smoke_note.py` in the `identity` module (`down_revision` is the `0001` migration of that module). Its `upgrade` calls `op.create_table` for `smoke_note` in the module's schema, with an `id` primary key and a nullable text column `note`. Its `downgrade` calls `op.drop_table`. Nothing is rewritten or backfilled. No module has a table yet, so there is no existing table to add a column to.

**Blocked by:** none

**Status:** open

**Note for the clone:** `backend/tests/test_module_generator.py::test_committed_module_matches_generator_output` compares each module's whole tree with the generator's output, so a second migration fails it. In the throwaway clone, change `tree()` there to skip files under `migrations/versions/` other than `0001_*` (spec 01 needs the same change for real). Do this on `main` of the clone before `/build 90`, or let task 04 do it (then it touches one more file, which is allowed here).

- [ ] The migration creates one table with a nullable column and adds nothing destructive
- [ ] `make check` passes
