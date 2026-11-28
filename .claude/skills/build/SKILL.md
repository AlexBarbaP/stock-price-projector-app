---
name: build
description: Build an approved spec unattended through role subagents and the merge queue (`/build <spec-id>`). Orchestrator only.
---

Wraps the Matt Pocock skill `implement-spec`. It blocks model invocation: read its SKILL.md from the plugin (glob `~/.claude/plugins/cache/mattpocock/mattpocock-skills/*/skills/engineering/implement-spec/SKILL.md`, newest version; the marketplace checkout `~/.claude/plugins/marketplaces/mattpocock/skills/engineering/implement-spec/SKILL.md` is the fallback) for the frontier, fresh-context and context-pointer rules, then follow the changes below. They replace its integration branch, PR and merger steps. `mattpocock-skills:code-review` and `mattpocock-skills:tdd` can be called through the Skill tool; `retro` cannot (see the end).

You are the orchestrator (Opus). All scheduling comes from `scripts/backlog.py`; do not compute the frontier yourself. Subagents get fresh context and pointers (spec, ticket, plan, commit), never copied text. Never set Fable as a model. Never commit on `main`, never push; only `make merge-ff` (via `make queue`) moves `main`. Shell forms use literal paths: `cd .worktrees/<spec>-<NN> && make ready`, `git -C .worktrees/<spec>-<NN> commit ...`.

## Start and resume

1. `python3 scripts/backlog.py approved <spec>`. If it exits non-zero, stop and show the reasons. It checks the BACKLOG row, the plan's approval line and, outside 00a-00e, that Foundation is done.
2. `python3 scripts/backlog.py init <spec>`, then `sync <spec>`, then `next <spec>`. Run in this order on a fresh start and after any stop (sleep, usage limit). A task in flight with no live agent is silent: treat it as stale.

## Loop

Repeat until `next` reports `all_terminal: true` (every task settled: landed, parked, abandoned, or held behind a parked or abandoned task) and `milestone: null` (every milestone closed). Whenever `gate_due` is true, run `/milestone <spec>`; if it adds fix-forward tasks, go back into the loop.

1. `backlog.py sync <spec>`, then `next <spec>`. For each item (it respects 3 in flight, 1 `ui`, 1 `schema`): `make task-up TASK=<task> SLOT=<slot>`; `backlog.py mark <spec> <NN> implementing --slot <slot>`.
2. **Implementer** (background): subagent `implementer`, `model` from `next` (`opus` for complex, else `sonnet`). Prompt: worktree path `.worktrees/<spec>-<NN>`, ticket, spec and plan paths. It builds with `mattpocock-skills:tdd` and commits. No ADR or manual writes.
3. `python3 scripts/backlog_check.py check <spec> <NN> --role implementer --worktree .worktrees/<spec>-<NN> --live` (merge-base diff plus staged, unstaged and untracked changes, so leftovers are caught here; no `--since`). The implementer must leave a clean tree. Uncommitted or untracked files, or `role_violations`, go back to the implementer; `clean -f` and `reset --hard` are guarded. On `hard_stops`, see Hard stops.
4. **Review** (`backlog.py mark <spec> <NN> reviewing`). Record the worktree's HEAD (`git -C .worktrees/<spec>-<NN> rev-parse HEAD`) as `<since>`. Fresh `reviewer` (Opus) runs `mattpocock-skills:code-review` with both axes, Standards and Spec, inline (no Agent tool) and writes `.backlog/<spec>/reviews/<NN>-r<round>.md` in the main checkout (git-ignored). Then `backlog_check.py check <spec> <NN> --role reviewer --since <since> --worktree .worktrees/<spec>-<NN>` must be clean. On a violation, discard that review, confirm the tree is clean (step 3) and start a fresh reviewer.
5. **Fix rounds**, at most 2 review rounds. If blocking findings exist, `mark implementing`, start a fresh implementer with the findings-file path, re-run the implementer check (step 3), then review again. A re-review blocks only on a finding left unfixed, a regression or an unmet acceptance criterion. When a merge round folds the doc-writer's checked docs into one squashed commit, add the trailer `Merge-round: squash` to it (ADR 0015, update 2026-11-28; the implementer check accepts `docs/` paths only with it). Everything else becomes `python3 scripts/backlog_report.py leftover <spec> --what ... --where ... --why ... --lines N [--schema] [--dependency] --task NN`. If blocking findings remain after round 2: `backlog_check.py raise <spec> <NN> --question ...` and `mark <spec> <NN> hard-stop` (see Hard stops).
6. **Docs** (`mark documenting`). Record HEAD as `<since>`. `doc-writer` adds or updates ADRs, manual, glossary and context map, uncommitted. Run `backlog_check.py check <spec> <NN> --role doc-writer --since <since> --worktree .worktrees/<spec>-<NN>` BEFORE committing; then `git -C .worktrees/<spec>-<NN> add -A` and `git -C .worktrees/<spec>-<NN> commit -m "docs(...): ..."` (conventional; the hook writes the ticket; skip the commit when the doc-writer changed nothing). `mark committed`.
7. `cd .worktrees/<spec>-<NN> && make ready`; `mark ready`. Then `make queue` from the main checkout and read its last JSON line, then `backlog.py sync <spec>`. A `needs-repair` task gets a repair round: spawn a fresh implementer (it gets the ticket's `failure` text and commits), `mark <spec> <NN> implementing --agent <id>` -> step 3 check -> `cd .worktrees/<spec>-<NN> && make ready` -> `mark <spec> <NN> ready` -> `make queue` -> `sync`. `parked` tasks hold their dependents; tell the owner in the terminal.
8. Record every question you or an agent answered itself: `python3 scripts/backlog_report.py decision <spec> --task NN --question ... --options ... --choice ... --reason ...`. Significant ones also get an ADR through a doc-writer.

Scope rule: found work becomes a task (`add-task`) only if the spec's acceptance criteria need it; otherwise a `leftover`.

## Hard stops

A hard stop holds only the stopped task and its dependents: they never enter the queue; independent tasks keep running and landing. `check` writes the question to `.backlog/<spec>/hard-stops/`; an agent can raise one with `backlog_check.py raise`. On any raised or detected stop, `backlog.py mark <spec> <NN> hard-stop`. Announce it in the terminal (no push or macOS notification) and ask the owner there. On the answer: `backlog_check.py answer <spec> <file> --answer TEXT`, log it with `decision`, `mark <spec> <NN> implementing`, and continue the task (a fix round re-runs the implementer check).

A milestone-level gate stop (from `/milestone`, keyed to a landed task) is never `mark`ed hard-stop or implementing; answer it with `backlog_check.py answer` and rerun the gate.

## Silence

At least every 20 minutes (schedule a long wakeup as a fallback while agents run), `python3 scripts/backlog.py stale <spec>`. Stop any agent listed (silent 60 minutes) and start a fresh one on the same task from its last commit. Call `backlog.py activity <spec> <NN>` when an agent reports.

## Milestones and end

- When `backlog.py milestone <spec>` shows all tasks of the milestone settled, run `/milestone <spec>` before starting the next one.
- At the end: first mark every task in `next`'s `held` list `abandoned --note "held by NN"`, so `close` sees every task settled.
- `backlog_report.py leftovers <spec>`. Skip this step if a `cleanup` milestone already exists (resume). Otherwise turn the `auto` list into a cleanup milestone with `add-task` (`--milestone cleanup --new-milestone`, last). After each `add-task`, run `python3 scripts/backlog_report.py mark-built <spec> <n> --task <new id>` (`n` from the leftover item, the id from `add-task`'s JSON), so later `leftovers` calls no longer list it. Run the loop for it and its `/milestone`.
- Add the closing task `<spec>-99-close`: `make task-up TASK=<spec>-99-close SLOT=<n>` with any free slot from `make task-list`. In its worktree `python3 scripts/backlog_report.py close <spec>`, then commit, `cd .worktrees/<spec>-99 && make ready`, `make queue`. It writes the decision log into `plan.md`, sets the row to `done` and writes `reports/end-of-spec.md`.
- The close task moved `main` after the last gate: run `make gate` again and record `backlog.py gate-result <spec> --milestone <last milestone> --sha <main sha> --pass|--fail --report gate-report.md`, so `/status` shows the gate on current `main`. If it fails, tell the owner in the terminal (a fix needs a new spec-level decision); do not add tasks.
- Resume after the close landed (row `done`, worktree `.worktrees/<spec>-99` gone): do not `task-up` 99 again; rerun only the final gate and the retro.
- Show the end-of-spec report in the terminal (parked tasks, owner-sized leftovers, hard stops). `retro` blocks model invocation: read its SKILL.md from the plugin (same glob with `retro`) and follow it inline.
- `building` is never committed; `/status` shows it live.
