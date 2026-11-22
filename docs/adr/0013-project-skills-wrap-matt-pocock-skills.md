# 0013. Project skills wrap Matt Pocock's skills for local files

- **Status:** accepted
- **Date:** 2026-11-22

## Context

The owner's workflow is grill, spec, plan, build, test, review with Matt Pocock's skills. Those skills assume a hosted tracker, an integration branch and pull requests. This project has local files only ([docs/agents/issue-tracker.md](../agents/issue-tracker.md)), never pushes, and its guards forbid any commit on `main` ([ADR 0009](0009-agent-guardrails.md)); `main` moves only through the merge queue ([ADR 0012](0012-merge-queue-steps-and-failure-handling.md)). Spec 00e, Grill Decisions 10 and 12.

## Decision

Five project skills live in `.claude/skills/`: `spec`, `plan`, `build`, `milestone`, `status`. The first four name the Matt Pocock skill they wrap (`/status` wraps none); each of those tells the agent to use that skill (through the Skill tool where the plugin allows it, otherwise as described below), then lists only the changes for this repo (local files, the queue, role agents, no integration branch or PR). The plugin sets `disable-model-invocation: true` on `implement-spec`, `grill-with-docs`, `to-spec`, `to-tickets` and `retro`, so the Skill tool cannot call them; the project skills tell the agent to read their SKILL.md from the plugin (found by glob, since the path changes with the version) and follow it inline. `code-review`, `tdd`, `grilling` and `domain-modeling` are called normally. The plugin is not pinned: the project skills follow it as it updates, and the naming makes a breaking update easy to find.

The orchestrator never commits on `main`, so tracked files change only through tasks:

- `/spec` and `/plan` write in one docs task `<spec>-00-docs`, a worktree made with `make task-up`. It stays open from `/spec` to the end of `/plan`, then is committed, `make ready` and `make queue` run once.
- Run-time additions are kept in `.backlog/<spec>/`. The closing task `<spec>-99-close` commits run-time task rows, their milestones and tickets, the decision-log rows and the `done` status ([ADR 0017](0017-backlog-layout-and-run-state.md)). Leftovers are not committed.

`docs/BACKLOG.md` statuses go `grilled` (`/spec`) -> `approved` (the owner says so) -> `planned` (docs task) -> `done` (closing task). `building` is shown live from run state, never committed.

## Consequences

- Nothing on `main` changes outside the queue, so the git guard needs no exception for the orchestrator.
- A plugin update can change a wrapped skill; fix the wrapper then. Tests do not check prompt wording.
- Two extra task ids per spec (`00`, `99`) are reserved, so a plan does not use them. This is a convention: `add-task` refuses `99`, but the plan parser accepts both.
