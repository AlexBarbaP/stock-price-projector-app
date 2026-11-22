# 0009. Agent guardrails and what they deny

- **Status:** accepted
- **Date:** 2026-11-22

## Context

From spec 01 on, agents build the app unattended at High autonomy and nobody reads the code before it lands on `main`. W8, W21, W22 and W24 say agents never push, write only in their own worktree, never read secrets, reach only allowed hosts, and never commit a secret. Spec 00c (Grill Decision 7) makes the rules part of the committed `.claude/settings.json`, so they apply to every Claude Code session in this repository, the owner's included. Each guard has a test that proves it bites and one that proves it allows normal work (W25).

## Decision

Four layers, each catching what the one before misses.

**1. PreToolUse hooks** (`.claude/hooks/`, stdlib Python run with `python3`, one config `guard-config.json` shared with their tests in `backend/tests/guards/`). Registered in `.claude/settings.json` in exec form (`"command": "python3", "args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/<name>.py"]`) with `"onFailure": "block"` and a 10 s timeout.

| Hook | Tools | Denies |
| --- | --- | --- |
| `write_guard.py` | Write, Edit, MultiEdit, NotebookEdit, Bash | Writes whose resolved path (symlinks and `..` followed) is outside the git top level of the call's `cwd`, except the session scratchpad. In Bash: `>`/`>>` targets and tee/cp/mv/rm/touch/mkdir/`sed -i`/ln/install/rmdir/truncate arguments. |
| `secret_read_guard.py` | Read, Grep, Glob, Bash | `.env` and `.env.*` (except `.env.example`), `~/.ssh`, `~/.aws`, `~/.config/gh`, `~/.docker/config.json`, `~/.netrc`, git credential files, `private/` (real broker exports), `security find-*`/`dump-keychain`, `git credential fill`, credential `git config`. |
| `git_guard.py` | Bash | `git push` in any form (also send-pack, http-push, subtree push); deleting branches, tags or refs; `--no-verify`; hook-bypass config (`-c core.hooksPath`, aliases, includes); force operations; anything that moves or rewrites `main` (commit, merge, rebase, reset, cherry-pick, pull on `main`; update-ref, filter-branch, filter-repo, reflog expire). Only `make merge-ff BRANCH=<name>`, in exactly that shape, moves `main`. |

The merge-queue ticket (post-commit git hook) and the gitleaks pre-commit hook are git hooks, not Claude Code hooks; they are installed by `make hooks` (ADR 0008, spec 00b).

**2. Permission deny rules** in `.claude/settings.json`. They are evaluated whatever a hook returns, and Claude Code feeds them into the sandbox too (`Edit` denies become sandbox `denyWrite`, `Read` denies become `denyRead`), so they also bind shell commands at the OS level:

- `Bash(git push *)`: the common push spelling, independent of the hook.
- `Edit(...)` on `.claude/settings.json`, `.claude/settings.local.json`, `.claude/hooks/**`, `scripts/merge-ff.sh`, `scripts/queue_ticket.py`, `.pre-commit-config.yaml`, `.git/hooks/**`: agents can't weaken their own guards. Changes to these files are made by the owner in an editor, outside Claude Code.
- `Read(...)` on `.env`, `.env.*` (with `Read(!.env.example)` carving the example back out), `private/**` and the home credential stores the secret-read guard lists.

**3. The Claude Code sandbox** (`sandbox.enabled: true`), the real backstop for everything the hooks' text matching can't see (scripts, `python -c`, variables, `curl -o`). It covers Bash commands and every child process:

- **Writes**: only the session's working directory, the per-user temp directory (`$TMPDIR`) and `sandbox.filesystem.allowWrite`, which lists only what the toolchain needs: `~/.cache/uv`, `~/.local/share/uv` (uv cache and managed Pythons), `~/.cache/pre-commit`, `~/Library/pnpm`, `~/Library/Caches/pnpm` (pnpm store and cache), `~/Library/Caches/ms-playwright` (browser cache). Claude Code also protects `.claude` settings files, `.git/hooks` and `.git/config` on its own.
- **Network**: only the hosts in [ADR 0010](0010-network-allowlist.md).
- **Docker**: testcontainers (inside `make check`'s pytest) and `docker compose` talk to the Docker daemon over its Unix socket. `sandbox.network.allowUnixSockets` lists `/var/run/docker.sock` and `~/.docker/run/docker.sock` (Docker Desktop), and `allowLocalBinding: true` lets tests reach mapped container ports on `localhost`. We do not use `excludedCommands`: it only matches the text of the call (a `make` target that runs Docker internally doesn't match) and runs the whole command unsandboxed.
- **Strict**: `allowUnsandboxedCommands: false` (Claude can't retry a blocked command outside the sandbox) and `failIfUnavailable: true` (no silent unsandboxed fallback).

**4. No credentials.** Agents hold no GitHub write credentials, and the credential stores are unreadable, so even a push that slipped past layers 1 and 2 has nothing to authenticate with.

**Fail closed.** A hook script that raises returns deny with the error in its reason (`_common.run_hook`). A hook that can't start, crashes outside that wrapper or times out blocks the call because of `onFailure: "block"`. Exit code 1 would not block, so the scripts never use it.

**Orchestrator and subagents** get the same hooks (Grill Decision 5). The git guard treats a hook call with a non-empty `agent_id` as a subagent: subagents may not create or switch branches or add or remove worktrees; the orchestrator may, until spec 00d's scripts take that over. The merge queue (00d) runs as the owner's process outside Claude Code and is not subject to these hooks.

## Consequences

- Known limits, accepted: the hooks are pattern checks, not parsers, so their docstrings list what they miss (writes or reads hidden in scripts, interpreters, variables, globs). The sandbox and missing credentials cover those. Permission `Bash(...)` rules match command text only (`git -C . push` isn't matched by the rule, but is by the git guard).
- **Docker socket trade-off**: access to the Docker socket is control of the Docker daemon, which can mount any host path into a container. A determined agent could use it to escape the sandbox's filesystem limits. We accept it because testcontainers is how the backend tests reach Postgres (spec 00b) and the owner's Mac is the only host. If that changes, run tests against a pre-started database instead and drop the socket.
- Hook commands themselves run outside the sandbox with the owner's access. That is why the hook folder is edit-denied and covered by tests.
- In-process tools (Read, Edit, WebFetch) are governed by hooks and permission rules, not by the sandbox.
- Worktrees (00d) must be inside the session's working directory, or each agent session must start in its worktree, because the sandbox allows writes only there.
- Observed on activation (2026-11-22): sandboxed commands can't run `git worktree add`/`move`/`remove` (the repository's `.git/worktrees` is read-only to them) and can't create a git repository inside the project (`.git/config` and `.git/hooks` are protected at any depth). 00d's worktree scripts therefore run as the owner's process, or the owner runs them, as the merge queue already does.
- Open gap on activation: the sandbox does not honour the `Read(!.env.example)` carve-out, so sandboxed shell commands can't read `.env.example` (the Read tool can). The fake-identifier scan skips it inside the sandbox, `make up` can't copy it there, and git sees it as deleted, so pre-commit's stash of unstaged changes fails (`git checkout -- .`: "unable to create file .env.example") and aborts any commit made while other files have unstaged edits. Fix (owner, since agents can't edit settings): add `"allowRead": ["./.env.example"]` to `sandbox.filesystem` and assert it in `test_claude_settings.py`. Until then, commit with no unstaged changes.
- Observed on activation: pip inside the sandbox fails TLS verification (`OSStatus -26276`, macOS trust service unreachable), so pre-commit can't build a hook environment there (uv and curl work). Hook environments are built once by `make hooks`, which the owner runs outside the sandbox; `PIP_USE_DEPRECATED=legacy-certs` works around it for a one-off. We do not set `enableWeakerNetworkIsolation`.
- The owner can override anything for their own sessions in the git-ignored `.claude/settings.local.json` (see the manual); that file is edit-denied to agents.
- `make hooks` writes `.git/hooks`, which agents can't, so the owner runs it (00d runs it during worktree setup, outside the agent sandbox).
- Changing a guard: edit the config or hook, extend its test, update this ADR. `backend/tests/guards/test_claude_settings.py` keeps the registrations, deny rules and sandbox settings honest.
