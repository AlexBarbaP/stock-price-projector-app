# 0016. Hard-stop rules

- **Status:** accepted
- **Date:** 2026-11-22

## Context

A build runs without the owner. Three kinds of change should never land on an agent's say-so: ones that can lose data, ones that add third-party code, and ones that open the network. Spec 00e, Grill Decisions 5 to 7.

## Decision

`scripts/backlog_check.py check` applies these rules to a task diff (see [ADR 0015](0015-orchestrator-roles-and-models.md) for which diff). Only added lines count, and only the diff.

- **destructive-migration**: in a file under a `migrations/` directory, code outside `downgrade()` that calls `drop_table`, `drop_column`, `rename_table` or `alter_column` with `new_column_name=` or `type_=`, or holds a SQL string (plain literal, f-string or `+` chain) with `UPDATE ... SET`, `DELETE FROM`, `TRUNCATE`, `ALTER ... TYPE`, `DROP TABLE|COLUMN|SCHEMA` or `RENAME`. A `downgrade()` is ignored. Additive migrations pass.
- **dependency**: a package name new to a `pyproject.toml` list (`[project] dependencies`, `[project.optional-dependencies]`, `[dependency-groups]`, `[tool.uv] dev-dependencies`) or a `package.json` dependency map that neither the spec nor `docs/prd/4-technology-stack-prd.md` names. Both are read from `main`, so a task cannot add its own dependency to the list. Names compare case-insensitively with `-`, `_` and `.` equal.
- **host**: a host new to `network_allowlist` in `.claude/hooks/guard-config.json`, or an `http(s)://` host in an added source line that is not on `main`'s allowlist. Ignored: localhost, loopback, hosts without a dot, `example.*`, `*.test`, `*.invalid`, `xmlns` and JSON `$schema` values; docs, tests and Markdown are not source.
- **agent**: an agent raises one itself with `backlog_check.py raise`, for example unresolved review findings.

**Scope of a stop.** Only the stopped task and the tasks that depend on it wait; they never enter the queue. Independent tasks keep running and landing. The question goes to `.backlog/<spec>/hard-stops/<NN>-<n>.md` and the orchestrator announces it in the terminal; there is no push or macOS notification (`osascript` is blocked by the sandbox).

A flaky or environmental gate failure in `/milestone` is a milestone-level stop: only the hard-stop file is written, keyed to the milestone's last landed task, and no task is marked.

**Answers.** The owner's answer is recorded with `backlog_check.py answer` and in the decision log. A finding identical (task, kind, file, detail) to an open stop is not written twice; one identical to an answered stop is reported as `answered` and does not fail the check, so an answered stop is not raised again.

## Consequences

- The rules are heuristics over the diff. They can miss a hand-built destructive call; the reviewer and the owner's read of milestone reports remain.
- A false positive costs one question; the answer is remembered.
- Changing a rule means changing `scripts/backlog_check.py`, its tests and this ADR.
