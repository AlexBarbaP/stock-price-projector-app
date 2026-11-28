# 0015. Orchestrator roles and models

- **Status:** accepted
- **Date:** 2026-11-22

## Context

`/build` runs unattended for hours. Each role needs fixed tools and a default model, and nobody reviews the code by hand, so the orchestrator must check from the diff that each role stayed in its lane. Spec 00e, Grill Decisions 3, 4, 9 and 13.

## Decision

**Engine.** The orchestrator is the Claude Code session running `/build`. It starts background subagents with the Agent tool and takes every scheduling decision from `scripts/backlog.py` (frontier, limits, silence). No workflow script.

**Roles** are committed in `.claude/agents/`:

| Agent | Model | Does |
| --- | --- | --- |
| `explorer` | Haiku | read-only search |
| `implementer` | Sonnet; Opus when the task is `complex` (the orchestrator passes `model`) | builds one ticket test-first in its worktree and commits; no ADR or manual |
| `reviewer` | Opus | fresh review on two axes (Standards, Spec); changes nothing |
| `doc-writer` | Sonnet | ADRs, manual, glossary, context map; leaves changes uncommitted |
| `milestone-reviewer` | Opus | reviews a milestone's diff after its gate |

The orchestrator is Opus. No agent ever uses the Fable model.

**Path rules**, checked by `scripts/backlog_check.py check ... --role` on the diff: the implementer may not touch `docs/adr/` or `docs/manual/`; the doc-writer may touch only those, `docs/GLOSSARY.md` and `docs/context-map.md`; the reviewer may change nothing. Without `--since` the diff is merge-base(`main`)..`HEAD` (plus uncommitted changes for the reviewer). With `--since <sha>` it is `<sha>..HEAD` plus uncommitted changes: `/build` records `HEAD` before the reviewer or doc-writer starts, so the reviewer must show no diff and the doc-writer's uncommitted docs are checked before the orchestrator commits them. A violation sends the task back to the right role.

**Review rounds.** At most 2 per task. A re-review blocks only on a finding left unfixed, a regression or an unmet acceptance criterion; the rest become leftovers. Blocking findings after round 2 raise a hard stop ([ADR 0016](0016-hard-stop-rules.md)).

**Silence.** `backlog.py` records each agent's start and last activity (the later of an `activity` call and the newest commit on the task branch). The orchestrator checks at least every 20 minutes; `backlog.py stale` lists agents silent for 60 minutes, which the orchestrator stops and replaces with a fresh agent from the last commit.

## Consequences

- Role discipline is enforced by a script reading diffs, not by trusting prompts.
- The doc-writer's commit is the orchestrator's, so the docs check runs before it.
- The review cap bounds cost; unresolved findings reach the owner as a hard stop, not as silent debt.

## Update 2026-11-28 (spec 13 docs task): docs in a squashed merge-round commit

The implementer's path rule gains one exception. A `docs/` path is accepted, and listed under `squashed_docs` in the check output, when two things hold:

- in `ref..HEAD`, only non-merge commits carrying the trailer `Merge-round: squash` change it;
- it has no uncommitted change.

That trailer marks the repair that folds the doc-writer's already-checked docs into one commit after a merge round. Whoever squashes must add the trailer. `/build`'s squash step says so.
