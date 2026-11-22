# 0011. Worktree stacks and port slots

- **Status:** accepted
- **Date:** 2026-11-22

## Context

`/build` runs up to three tasks at once (W9). Parallel agents in one checkout would step on each other's branches, database and ports (W10), and every task must start from the latest `main` (W5). Spec 00d (Grill Decisions 5–8) asks for one command that gives a task an isolated worktree with its own Compose project, volume and ports, one command that removes all of it, and nobody but the orchestrator creating worktrees or task branches.

## Decision

**Commands.** `make task-up TASK=<spec-id>-<NN>-<slug> SLOT=<1..3>`, `make task-down TASK=<spec-id>-<NN>[-<slug>] [FORCE=1]`, `make task-list`, `make task-clean`, all running `scripts/task_stack.py` (stdlib, Python 3.9+). Inputs reach the script through the environment, never the recipe text, so a hostile value can't inject shell. The script and the `Makefile` are edit-protected (ADR 0009).

**Layout.** `task-up` creates the worktree `.worktrees/<task-id>/` inside the repository (git-ignored, and excluded by ruff, pyright, ESLint, Prettier, Vitest, gitleaks, the fake-identifier scan and import-linter) on a new branch `task/<TASK>` from the tip of `main`, the ADR 0008 convention, so the first commit there writes the task's merge-queue ticket. It refuses unless the git `post-commit` hook is installed (`make hooks`), and runs `pnpm install --frozen-lockfile --prefer-offline` in the worktree's `frontend/` so `make check` works there. It starts no stack: `make check` needs none, and the implementer runs `make up` in the worktree when it needs the running app.

**Env and ports.** The worktree's git-ignored `.env` is generated from its `.env.example`: `COMPOSE_PROJECT_NAME` becomes `<base>-<task-id>`, `DB_VOLUME` gets the same prefix (only these two keys are renamed; other values that happen to start with the base name stay as they are), and every numeric `*_PORT` becomes its default + 100 × slot. Slot 0 is the owner's main checkout (the defaults); slots 1–3 are tasks. The gate keeps its own 18xxx ports (ADR 0007), so it never clashes with a slot.

**Slot registry.** `.backlog/slots.json` in the main checkout maps slot to `{task, task_id, branch, worktree, project, volume, created}`. Every read-modify-write holds an exclusive `flock` on `.backlog/slots.lock` and writes atomically (temp file, then rename), like the tickets. `task-up` refuses a slot that is taken, a task that already holds a slot, an existing worktree directory and an existing branch. An entry whose worktree is gone (after a crash) shows as stale in `task-list`; `task-clean` drops stale entries and runs `git worktree prune`.

**Teardown.** `task-down` refuses a parked task (`.backlog/parked/<task-id>.json`, ADR 0012) and a worktree with uncommitted changes unless `FORCE=1` (on a parked task, `FORCE=1` abandons it: the parked file is removed too). The parked check runs under the slot lock. Otherwise it stops the task's Compose stack if one runs (`docker compose down -v`), removes its volume, the worktree and the slot entry. It **never deletes the branch**: deleting refs is denied to agents (ADR 0009) and a landed branch is already on `main`, so the owner prunes landed `task/` branches by hand (see the manual).

**Guard.** The git guard denies `git worktree add|remove|move`, `git checkout -b/-B/--orphan`, `git switch -c/-C/--orphan`, `git branch <new>` and `git stash branch` to every agent, the orchestrator included (rule `worktree-via-make`). The four targets are allowed for the orchestrator only, in exactly the shapes above (TASK and SLOT checked against patterns in `guard-config.json` that a test keeps equal to the script's), with nothing wrapped around them and no variable exported in the same command. Running `scripts/task_stack.py` directly is denied; reading it is fine. Switching to an existing branch stays allowed for the orchestrator (it creates nothing and can't move `main`).

## Consequences

- One command gives a task a clean, isolated stack; three run side by side without anyone tracking ports.
- The worktree lives inside the repository, so sessions started in the main checkout can write it; every tree-scanning tool needs the `.worktrees/` exclusion, and a test checks each one.
- Landed `task/` branches accumulate until the owner prunes them; that is the price of agents never deleting refs.
- The registry is advisory: a worktree created by hand outside `task-up` holds no slot. The guard makes that impossible for agents.
- Tests: `backend/tests/guards/test_task_stack.py` (throwaway repository; Docker only for tearing down a running stack) and the `worktree-via-make` cases in `test_git_guard.py`.
