# 03: Hard-stop and role checks on a task diff

**Spec:** docs/specs/00e-project-skills-orchestration.md (Grill Decisions override the body)
**Plan:** docs/plans/00e-project-skills-orchestration/plan.md ("Shared contract for tickets 02–05" is binding)

**What to build:** `scripts/backlog_check.py`: `check`, `raise`, `open`, `answer` as in the plan's table, applying spec Grill Decisions 4 and 7.

**Blocked by:** 01

**Status:** open

- [ ] Destructive migration bites: drop_table, drop_column, rename_table, alter_column new_column_name, op.execute with UPDATE/DELETE/TRUNCATE/ALTER … TYPE (only in added lines of files under a `migrations/` directory)
- [ ] Additive migration (create_table, add_column, create_index) passes
- [ ] Dependency bites: new entry in pyproject.toml `[project] dependencies` / `[dependency-groups]` / `[project.optional-dependencies]` or package.json `dependencies`/`devDependencies`/`peerDependencies`/`optionalDependencies` whose name is in neither the spec nor the stack PRD; a name mentioned there passes; version bumps of existing entries pass
- [ ] Host bites: new host in guard-config `network_allowlist`; new http(s) URL host in added source lines not on the allowlist (localhost, 127.0.0.1, example.*, *.test, *.invalid ignored; docs/ and tests are not 'source')
- [ ] Role rules: implementer touching docs/adr/ or docs/manual/; doc-writer outside docs/adr/, docs/manual/, docs/GLOSSARY.md, docs/context-map.md; reviewer with any diff (committed or uncommitted)
- [ ] Each new hard stop writes `.backlog/<spec>/hard-stops/<NN>-<n>.md` (front matter task, kind, status: open); re-running `check` does not duplicate an open identical stop
- [ ] `raise`, `open`, `answer` work as specified
- [ ] Table-driven tests in `backend/tests/guards/test_backlog_check.py`: each rule bites and its near-miss passes (throwaway repos, real script via subprocess)
- [ ] stdlib only, Python 3.9 compatible, ruff + pyright clean
