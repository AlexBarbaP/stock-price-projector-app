# 0014. Plan file format

- **Status:** accepted
- **Date:** 2026-11-22

## Context

`/build` needs a plan it can read without an LLM: which tasks exist, what blocks what, which are `ui` or `schema`, how big, and which milestone. The owner also needs one place to see the approval and the decisions made during a build. Spec 00e, Grill Decisions 1, 8 and 10; ticket format from 00a to 00d.

## Decision

A plan is a folder `docs/plans/<spec-id>-<name>/`. Tickets stay in `issues/<NN>-<slug>.md`. `plan.md` holds, in order:

1. the spec link and the approval line `Approved by the owner on <YYYY-MM-DD>.`, written when the owner says "approved";
2. a **Milestones** table (`Milestone | Goal | Est. lines`), groups of about 2,000 estimated lines;
3. a **Task graph** table (`ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone`);
4. a **Decision log** table (`Date | Task | Question | Options | Choice | Reason`).

The first two tables are machine-read by `scripts/backlog.py` and their headers are fixed; so is the Decision log heading and header, which `init` checks so `close` cannot fail at the end. `ID` is two digits (`00` and `99` are reserved for the docs and closing tasks: the parser refuses both and `add-task` never takes `99`). The `Slug` column replaces the ticket link of the spec's first design: the ticket is `issues/<ID>-<Slug>.md`. `ID` is two digits, `Slug` matches `[a-z0-9][a-z0-9-]*` (the stack name is `<spec-id>-<ID>-<Slug>`), `Blocked by` is `—` or comma-separated IDs, `Complexity` is `standard` or `complex`, `UI` and `Schema` are `✓` or empty, `Lines` excludes tests, generated code and docs. An unknown blocker, a blocker in a later milestone, a cycle, a bad cell or a duplicate ID is an input error (exit 2). `complex` tasks get an Opus implementer ([ADR 0015](0015-orchestrator-roles-and-models.md)); `ui` and `schema` tasks run one at a time.

`building` is not a stored status: it is derived from run state while any task is not terminal. The decision log is filled by the closing task from `.backlog/<spec>/decisions.jsonl`, so parallel tasks never edit one committed table ([ADR 0017](0017-backlog-layout-and-run-state.md)).

## Consequences

- Plans are plain Markdown; the owner can read and edit them, and a typo in a table header fails loudly at `init`.
- Adding a column means changing the parser and this ADR together.
- Milestone size is an estimate; `/milestone` reports the actual changed lines for comparison only.
