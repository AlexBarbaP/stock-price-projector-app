---
id: "00c"
title: Agent guardrails
depends_on: ["00a"]
prd_refs: [W8, W21, W22, W23, W24, W25, S4]
modules: [tooling]
---
# 00c — Agent guardrails

> Grilled and approved on 2026-11-22. Decisions are in "Grill Decisions" below. Status and readiness live in docs/BACKLOG.md.

## Problem Statement

From spec 01 onward, agents build the app unattended at High autonomy, and nobody reads the code before it lands on `main`. Left unguarded, an agent could push to GitHub, delete a branch, rewrite the history of `main`, write into another task's worktree or into the owner's home folder, read API keys or SSH keys, commit a secret or a real broker export, or reach hosts it has no reason to talk to. The owner can't watch every tool call, so a machine has to refuse these actions, and each refusal needs a test proving it actually works (W25).

## Solution

A small set of tested Claude Code hooks, plus committed sandbox and permission settings, that together enforce W8, W21, W22 and W24:

- **Write guard:** denies any file write outside the agent's own worktree.
- **Git guard:** denies `git push`, branch deletion, and any history rewrite of `main` (force operations, resets of `main`, rebases that target `main`, `filter-branch` and similar).
- **Secret-read guard:** denies reads of `.env` files, `~/.ssh`, and other credential stores (cloud CLI credentials, keychains, git credential helpers, `.netrc`).
- **Merge-queue ticket hook:** a git post-commit hook writes or replaces a merge-queue ticket (`ready: false`) on every task-branch commit; `make ready` marks it ready for the queue built in 00d.
- **Fast-forward merge script:** `make merge-ff` is the only allowed way to move `main` (fast-forward only); 00d's queue reuses it.
- **Secret-scan commit block:** commits with a secret are blocked. This reuses the gitleaks pre-commit hook from 00b and makes it cover agent commits too.
- **Sandbox settings:** `.claude/settings.json` sets the Claude Code sandbox with writes limited to the worktree and the network limited to the allowed hosts in the agentic workflow PRD's Parameters table.
- **Real-exports folder:** a gitignored folder for real broker exports, which agents may not read.

The hooks stay light: pattern checks on the tool call, never builds or tests (W22).

## User Stories

1. As the owner, I want agents to be unable to `git push`, so that nothing reaches GitHub unless I push it by hand (W8).
2. As the owner, I want agents to hold no GitHub write credentials, so that even a bypassed hook can't push.
3. As the owner, I want branch deletion denied to agents, so that a parked task's branch and its evidence survive.
4. As the owner, I want any history rewrite of `main` denied, so that the rebase-and-fast-forward history (W6) can't be broken by an agent.
5. As the owner, I want writes outside the agent's worktree denied, so that parallel tasks can't damage each other's work or my files.
6. As the owner, I want reads of `.env`, `~/.ssh` and other credential stores denied, so that agents never see my secrets (W22).
7. As the owner, I want the real broker exports in a gitignored folder that agents can't read, so that real account numbers and holdings never enter an agent's context or the repository (W23).
8. As the owner, I want a commit holding a secret blocked, so that no secret enters the repository, ever (W24, S4).
9. As the owner, I want the network limited to package registries, Docker Hub/GHCR, read-only GitHub, the Anthropic API and Yahoo Finance, so that agents can't leak data or call paid services (W21).
10. As the owner, I want the sandbox and permission settings committed, so that every worktree and every session gets the same limits.
11. As the owner, I want every hook to have a test that proves it denies the forbidden action, so that a guard that quietly stopped working is caught (W25).
12. As the owner, I want every hook to also have a test that proves it allows the normal action, so that guards don't block legitimate work and stall unattended runs.
13. As the owner, I want hooks that run fast and never run heavy checks, so that they don't slow every tool call (W22).
14. As an agent, I want a clear denial message saying which rule blocked me and why, so that I can change my approach instead of retrying the same call.
15. As an agent, I want to write freely inside my own worktree, so that guards don't get in the way of building my task.
16. As an agent, I want committing, rebasing my own task branch and running local git commands to keep working, so that normal TDD work isn't blocked.
17. As the orchestrator, I want to keep the rights it needs (creating worktrees and task branches from `main`, W5), so that the guards stop subagents without stopping orchestration.
18. As the merge queue, I want a ticket written or refreshed automatically on every task-branch commit, so that the queue always knows each task's latest head.
19. As the merge queue, I want the ticket to follow one documented format, so that 00d can read it without guessing.
20. As the merge queue, I want to take only tickets marked ready by `make ready`, so that half-finished work never enters `main`.
21. As the owner, I want a hook that is denied or crashes to fail closed (deny), so that a broken guard never silently allows a forbidden action.
22. As the owner, I want the guard rules written down in an ADR and the user-facing notes in the manual, so that I can see what agents may and may not do.
23. As the owner, I want to be able to install or reinstall the hooks in a fresh clone with one make target, so that a new worktree is protected from the start.

## Implementation Decisions

- **Hooks are Claude Code `PreToolUse` hooks** (plus one post-commit trigger for the ticket) registered in the committed `.claude/settings.json`. Each is a small standalone script with no dependency on the app code.
- **Worktree root detection:** a hook works out the worktree root from the session's working directory (the git top level). Every write target is resolved to an absolute, symlink-free path and must sit under that root. Shared temporary folders the sandbox allows (the session scratchpad) are the only exceptions, listed in one place.
- **Git guard rules (deny):** `git push` in any form; `git branch -d/-D`, `git push --delete`, deleting refs; any command that moves or rewrites `main` other than the merge queue's fast-forward (force flags, `reset` on `main`, `rebase` with `main` as the branch being rewritten, `filter-branch`, `filter-repo`, `update-ref` on `main`, `reflog expire`). The merge queue runs as the owner's process outside the agent sandbox (see 00d), so it isn't subject to the agent hook.
- **Secret-read guard:** denies Read, Grep and shell access to `.env*` (except `.env.example`), `~/.ssh`, `~/.aws`, `~/.config/gh`, `~/.docker/config.json`, `~/.netrc`, git credential stores, the macOS keychain CLI, and the real-exports folder. The list lives in one config file used by both the hook and its tests.
- **Real-exports folder:** a single gitignored folder at the repository root (name confirmed in the grill) where the owner keeps real DEGIRO/IBKR exports. It is denied to agents for reading.
- **Secret scanning:** gitleaks runs in the git pre-commit hook (built in 00b, Q10/S4). 00c makes sure it also runs for agent commits inside worktrees (hooks are installed per worktree, or via a shared hooks path) and that `--no-verify` is denied to agents.
- **Merge-queue ticket (interface consumed by 00d):** one file per ticket in `.backlog/queue/`, written or replaced by a git post-commit hook on every commit to a task branch (not on `main`). Fields: task id, spec id, branch name, worktree path, head commit SHA, `ready` (false on commit; `make ready` sets true for the current head; a later commit resets it to false), timestamp, attempt count (starts at 0). Re-committing on the same branch replaces the ticket (latest head wins). 00d owns reading, ordering and removing tickets. The exact format is written down in an ADR shared by 00c and 00d.
- **Sandbox settings:** `.claude/settings.json` turns on the Claude Code sandbox, with filesystem writes limited to the worktree and the network allowlist from the Parameters table: PyPI, npm, Docker Hub/GHCR, GitHub (read only), the Anthropic API, Yahoo Finance (only for recording adapter responses). Permission rules deny `git push`, editing `.claude/settings.json` and editing the hooks themselves.
- **No GitHub write credentials for agents:** documented in the manual. A check in the hook test suite confirms that `git push` against a dummy remote is denied by the hook even before reaching credentials.
- **Fail closed:** a hook that errors returns deny with the error in its message.
- **ADRs:** "Agent guardrails and what they deny", "Merge-queue ticket format" (shared with 00d), "Network allowlist".
- **Make target:** `make hooks` installs the git hooks into the current clone or worktree. It runs automatically as part of worktree setup in 00d.

## Testing Decisions

- A good test runs the hook the way Claude Code calls it, with a JSON tool-call payload on stdin, and checks only the decision (allow or deny) and the reason. It never tests the hook's internals.
- **Seam (proposed, confirm in grill):** the hook's command-line contract (tool-call JSON in, decision out). One table-driven test suite per hook, holding cases that must be denied and cases that must be allowed. This is the only seam.
- **Seam (confirmed in grill):** for the ticket hook, a throwaway git repository in a temporary folder. A task-branch commit → exactly one ticket with the documented fields and `ready: false`; `make ready` → `ready: true`; another commit → replaced, `ready: false`; a commit on `main` → no ticket.
- Secret scanning is tested by committing a fake secret-shaped value in a throwaway repository and expecting the commit to fail. This proves the guard bites (W25).
- Sandbox settings are tested by a schema check of `.claude/settings.json`: the allowlist equals the Parameters table, and the deny rules are present.
- Every test is part of `make check` (from 00b), so a broken guard fails the fast gate.
- Prior art: none in the repository yet. The tests follow the guard-test pattern 00b sets for its gates.

## Acceptance Criteria

- [ ] An agent's `git push` (any form) is denied with a clear message, and a test proves it.
- [ ] Branch deletion and every listed history-rewrite command on `main` are denied, and a test proves each one.
- [ ] Writes outside the worktree, including via `..` and symlinks, are denied; writes inside are allowed. Tests prove both.
- [ ] Reads of `.env`, `~/.ssh`, the listed credential stores and the real-exports folder are denied; `.env.example` is readable. Tests prove both.
- [ ] A commit containing a fake secret is blocked, and `--no-verify` is denied to agents.
- [ ] Every task-branch commit writes or replaces one merge-queue ticket in the documented format with `ready: false`; `make ready` sets `ready: true`; commits on `main` write none.
- [ ] `make merge-ff BRANCH=…` fast-forwards `main` and refuses anything that isn't a fast-forward; the git guard allows it and denies every other way of moving `main`.
- [ ] `make check` (uv, pnpm, Docker/testcontainers) still passes inside the sandbox.
- [ ] `.claude/settings.json` turns on the sandbox with exactly the allowed hosts from the Parameters table, and a test checks it.
- [ ] A hook that crashes denies the action.
- [ ] The real-exports folder exists, is gitignored, and is listed in the manual.
- [ ] The ADRs listed above are written and indexed.
- [ ] All hook tests run in `make check`.

## Out of Scope

- Pre-commit format, lint and gitleaks configuration itself → 00b.
- The fake-identifier check over fixtures, seeds and cassettes (W23) → 00b.
- Reading tickets, rebasing, running the fast gate and fast-forwarding `main` → 00d.
- Creating worktrees and branches → 00d (scripts) and 00e (orchestrator).
- Deployment hardening of the app itself (H1–H5) → 99.

## Grill Decisions

Grilled on 2026-11-22. 00b dropped the done check, which reshaped the ticket design.

1. **Ticket on every task-branch commit**, latest head wins. The 00d queue runs `make check` itself before merging.
2. **Trigger:** a git post-commit hook, installed by `make hooks` alongside pre-commit (shared hooks path so worktrees get it too).
3. **Ready flag:** tickets start `ready: false`; the implementer's last step is `make ready`, which sets `ready: true` for the current head. The queue takes only ready tickets.
4. **Auth hard stop:** not now, as the PRD says.
5. **Orchestrator:** same hooks as subagents. Exception: creating worktrees and branches through the 00d scripts. Subagents may not create or switch branches.
6. **Moving `main`:** only via `make merge-ff` (fast-forward only), allowed by exact command match in the git guard. 00d's queue reuses it. Until 00d, the supervised orchestrator merges Foundation specs with it.
7. **Scope:** the committed `.claude/settings.json` (sandbox, network allowlist, hooks, permission denies) applies to every Claude Code session in this repo, including the owner's; local overrides go in the git-ignored `.claude/settings.local.json`. uv, pnpm, Docker and testcontainers must keep working under the sandbox.
8. **Real-exports folder:** `private/exports/` (decided in 00a).

## Further Notes

- These guards are the reason High autonomy is safe without PR review. Spec 00e's Start gate requires every guard's test to pass.
- Keep the deny lists in one config file read by both the hooks and the tests, so the tests can't drift from the rules.
