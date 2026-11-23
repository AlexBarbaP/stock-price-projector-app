# 0009. Agent guardrails and what they deny

- **Status:** accepted
- **Date:** 2026-11-22

## Context

From spec 01 on, agents build the app unattended at High autonomy and nobody reads the code before it lands on `main`. W8, W21, W22 and W24 say agents never push, write only in their own worktree, never read secrets, reach only allowed hosts, and never commit a secret. Spec 00c (Grill Decision 7) makes the rules part of the committed `.claude/settings.json`, so they apply to every Claude Code session in this repository, the owner's included. Each guard has a test that proves it bites and one that proves it allows normal work (W25).

## Decision

Four layers, each catching what the one before misses.

**1. PreToolUse hooks** (`.claude/hooks/`, stdlib Python 3.9+ run with the system `python3`, one config `guard-config.json` shared with their tests in `backend/tests/guards/`). One dispatcher, `guard.py`, is the only registered hook: matcher `Write|Edit|MultiEdit|NotebookEdit|Read|Grep|Glob|Bash`, exec form (`"command": "python3", "args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/guard.py"]`), `"onFailure": "block"`, 10 s timeout. It runs the three guards below in one process per tool call (W22), sharing the parsed payload, the config, the worktree root and cached git queries; the first deny wins. Cost per call: the worktree root is found by walking up to the nearest `.git` (no subprocess), the current branch is asked of git only when a rule needs it (for example `git commit`), and every git query has a 2 s timeout. Common calls (`ls`, `git status`, Write, Read) start no git process at all; a test counts them. The write and git guards share one shell tokenizer (`_common.py`): heredoc bodies are data, `$(...)`/backticks are checked as commands, and `cd`/`pushd` targets accumulate. The guard code is linted and type-checked like the backend (ruff with the same rules and complexity limit, pyright strict), as Python 3.9.

| Hook | Tools | Denies |
| --- | --- | --- |
| `write_guard.py` | Write, Edit, MultiEdit, NotebookEdit, Bash | Writes whose resolved path (symlinks and `..` followed) is outside the worktree of the call's `cwd`, except the session scratchpad. In Bash: `>`/`>>` targets and tee/cp/mv/rm/touch/mkdir/`sed -i`/`--in-place[=suffix]`/ln/install/rmdir/truncate arguments (also behind env/timeout/xargs/sudo), resolved from every directory a `cd`/`pushd` may have left the command in. |
| `secret_read_guard.py` | Read, Grep, Glob, Bash | `.env` and `.env.*` (except `.env.example`), `~/.ssh`, `~/.aws`, `~/.config/gh`, `~/.docker/config.json`, `~/.netrc`, git credential files, `private/` (real broker exports), `security find-*`/`dump-keychain`, `git credential fill`, credential `git config`. |
| `git_guard.py` | Bash | `git push` in any form (also send-pack, http-push, subtree push); deleting branches, tags or refs; `--no-verify`; hook bypasses (`-c core.hooksPath`, aliases, includes, and on any command an assignment of `SKIP`, `GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_*`, `GIT_CONFIG_VALUE_*`, `GIT_CONFIG_PARAMETERS`, `GIT_CONFIG_GLOBAL` or `GIT_CONFIG_SYSTEM`, inline, via `env` or `export`); force operations; anything that moves or rewrites `main` (commit, merge, rebase, reset, cherry-pick, pull on `main`; update-ref, filter-branch, filter-repo, reflog expire); the GitHub CLI `gh` except `gh --version`/`gh version`/`gh help`. Only `make merge-ff BRANCH=<name>`, in exactly that shape, moves `main`; executing `scripts/merge-ff.sh` directly (as the command, through a wrapper, a shell or `source`) is denied, reading it is not. |

The merge-queue ticket (post-commit and post-rewrite git hooks) and the gitleaks pre-commit hook are git hooks, not Claude Code hooks; they are installed by `make hooks` (ADR 0008, spec 00b). A test installs the committed config with pre-commit in a throwaway repository and proves `git commit` of a fake secret fails, in the checkout and in a linked worktree.

**`gh` (W8).** We deny the GitHub CLI outright instead of telling read calls from write calls: `gh api` reads and writes through the same command (method flags, `-f`/`--input`, GraphQL mutations), and `gh auth token` prints a credential. Agents read code through git; the owner runs `gh` by hand.

**2. Permission deny rules** in `.claude/settings.json`. They are evaluated whatever a hook returns, and Claude Code feeds them into the sandbox too (`Edit` denies become sandbox `denyWrite`, `Read` denies become `denyRead`), so they also bind shell commands at the OS level:

- `Bash(git push *)`: the common push spelling, independent of the hook.
- `Edit(...)` on `.claude/settings.json`, `.claude/settings.local.json`, `.claude/hooks/**`, `scripts/**` (merge-ff.sh, queue_ticket.py, check.sh, gate.sh), `Makefile` (its `merge-ff` recipe is what the exact-shape allowance trusts; a test pins it to `@scripts/merge-ff.sh`), `.pre-commit-config.yaml`, `.git/hooks/**`: agents can't weaken their own guards or gates. Changes to these files are made by the owner in an editor, outside Claude Code.
- `Read(...)` on `.env`, `.env.*` (with `Read(!.env.example)` carving the example back out), `private/**` and the home credential stores the secret-read guard lists.

**3. The Claude Code sandbox** (`sandbox.enabled: true`), the real backstop for everything the hooks' text matching can't see (scripts, `python -c`, variables, `curl -o`). It covers Bash commands and every child process:

- **Writes**: only the session's working directory, the per-user temp directory (`$TMPDIR`) and `sandbox.filesystem.allowWrite`, which lists only what the toolchain needs: `~/.cache/uv`, `~/.local/share/uv` (uv cache and managed Pythons), `~/.cache/pre-commit`, `~/Library/pnpm`, `~/Library/Caches/pnpm` (pnpm store and cache), `~/Library/Caches/ms-playwright` (browser cache), and `./.backlog/queue` (the merge-queue tickets; `./` is the project root of the session). Claude Code also protects `.claude` settings files, `.git/hooks` and `.git/config` on its own.
- **Reads**: `sandbox.filesystem.allowRead: ["./.env.example"]`, because the sandbox does not honour the `Read(!.env.example)` carve-out.
- **Tickets from worktree sessions**: a session started in a linked worktree has that worktree as its project root, so `./.backlog/queue` points into the worktree, not the main checkout where tickets live (ADR 0008), and sandbox paths take no variables. 00d's worktree setup (an owner process) therefore adds the main checkout's absolute `.backlog/queue` path to the new worktree's git-ignored `.claude/settings.local.json` under `sandbox.filesystem.allowWrite` (lists merge with the committed file). Without it the post-commit hook still succeeds but prints a loud `NOT written` warning, and `make ready` fails, so the gap is visible rather than silent.
- **Network**: only the hosts in [ADR 0010](0010-network-allowlist.md).
- **Docker**: testcontainers (inside `make check`'s pytest) and `docker compose` talk to the Docker daemon over its Unix socket. `sandbox.network.allowUnixSockets` lists `/var/run/docker.sock` and `~/.docker/run/docker.sock` (Docker Desktop), and `allowLocalBinding: true` lets tests reach mapped container ports on `localhost`. We do not use `excludedCommands`: it only matches the text of the call (a `make` target that runs Docker internally doesn't match) and runs the whole command unsandboxed.
- **Strict**: `allowUnsandboxedCommands: false` (Claude can't retry a blocked command outside the sandbox) and `failIfUnavailable: true` (no silent unsandboxed fallback).

**4. No credentials.** Agents hold no GitHub write credentials, and the credential stores are unreadable, so even a push that slipped past layers 1 and 2 has nothing to authenticate with.

**Fail closed.** A hook script that raises, including a git query over its 2 s timeout, returns deny with the error in its reason (`_common.decide`; tests plant a broken config and a hanging `git` on `PATH`). A hook that can't start, crashes outside that wrapper or times out blocks the call because of `onFailure: "block"`. Exit code 1 would not block, so the scripts never use it.

**Worktrees (W21).** "Writes only in the agent's own worktree" is enforced by the write guard and the sandbox relative to the session's working directory: the worktree root is the nearest `.git` above `cwd`. Once 00d runs every implementer in its own linked worktree (its `cwd` is that worktree), it can't write into the main checkout or a sibling worktree; a test proves this for sibling worktrees and for one nested inside the checkout. A subagent that shares the orchestrator's `cwd` (the main checkout) can write anywhere in that checkout; we add no heavier mechanism for that case, because 00d gives each implementer its own worktree.

**Orchestrator and subagents** get the same hooks (Grill Decision 5). The git guard treats a hook call with a non-empty `agent_id` as a subagent: subagents may not create or switch branches or add or remove worktrees; the orchestrator may, until spec 00d's scripts take that over. The merge queue (00d) runs as the owner's process outside Claude Code and is not subject to these hooks.

## Consequences

- Known limits, accepted: the hooks are pattern checks, not parsers, so their docstrings list what they miss (writes or reads hidden in scripts, interpreters, variables, globs). The sandbox and missing credentials cover those. Permission `Bash(...)` rules match command text only (`git -C . push` isn't matched by the rule, but is by the git guard).
- **Docker socket trade-off**: access to the Docker socket is control of the Docker daemon, which can mount any host path into a container. A determined agent could use it to escape the sandbox's filesystem limits. We accept it because testcontainers is how the backend tests reach Postgres (spec 00b) and the owner's Mac is the only host. If that changes, run tests against a pre-started database instead and drop the socket.
- Hook commands themselves run outside the sandbox with the owner's access. That is why the hook folder is edit-denied and covered by tests.
- In-process tools (Read, Edit, WebFetch) are governed by hooks and permission rules, not by the sandbox.
- Worktrees (00d) must be inside the session's working directory, or each agent session must start in its worktree, because the sandbox allows writes only there.
- Observed on activation (2026-11-22): sandboxed commands can't run `git worktree add`/`move`/`remove` (the repository's `.git/worktrees` is read-only to them) and can't create a git repository inside the project (`.git/config` and `.git/hooks` are protected at any depth). 00d's worktree scripts therefore run as the owner's process, or the owner runs them, as the merge queue already does.
- Gap found on activation, now closed: the sandbox does not honour the `Read(!.env.example)` carve-out, so sandboxed shell commands couldn't read `.env.example` (pre-commit's stash of unstaged changes then failed). `sandbox.filesystem.allowRead: ["./.env.example"]` fixes it; `test_claude_settings.py` asserts it.
- Observed on activation: pip inside the sandbox fails TLS verification (`OSStatus -26276`, macOS trust service unreachable), so pre-commit can't build a hook environment there (uv and curl work). Hook environments are built once by `make hooks`, which the owner runs outside the sandbox; `PIP_USE_DEPRECATED=legacy-certs` works around it for a one-off. We do not set `enableWeakerNetworkIsolation`.
- The owner can override anything for their own sessions in the git-ignored `.claude/settings.local.json` (see the manual); that file is edit-denied to agents.
- `make hooks` writes `.git/hooks`, which agents can't, so the owner runs it (00d runs it during worktree setup, outside the agent sandbox).
- Changing a guard: edit the config or hook, extend its test, update this ADR. `backend/tests/guards/test_claude_settings.py` keeps the registrations, deny rules and sandbox settings honest.

## Update 2026-11-22: filesystem sandbox off (spec 00d grill)

The filesystem sandbox made `.git/worktrees` read-only to every shell command, so `git worktree add/remove` and any commit or rebase inside a linked worktree failed. No setting unlocks that path alone (an `allowWrite` entry doesn't override it), and `excludedCommands` matches command text only. The owner chose to turn the filesystem layer off: `"sandbox": {"filesystem": {"disabled": true}}` in `~/.claude/settings.json` (this key is user or managed scope only, so it can't live in the repo).

What still holds:

- **Network**: the sandbox still filters egress. With `strictAllowlist: true` the repo's `allowedDomains` is not applied, so the owner's `~/.claude/settings.json` repeats the same 15 hosts; keep it in step with `network_allowlist` in `guard-config.json` (ADR 0010).
- **Hooks**: the write guard, secret-read guard and git guard are now the main defence for shell writes and reads. Their known limits (scripts, interpreters, variables) are no longer backed by the OS layer.
- **Permission denies**: still enforced for the Read/Edit/Write tools and `Bash(git push *)`.

Consequences: the notes above about worktree setup, `make hooks` and ticket writes needing an owner process are obsolete; agents can create worktrees (orchestrator only, via `make task-up`), write tickets from worktrees and run `make hooks`. The `filesystem.allowWrite`/`allowRead` entries in `.claude/settings.json` stay harmless and take effect again if the owner re-enables the filesystem layer.

## Update 2026-11-22: worktrees and task branches only through make (spec 00d, ticket 04)

The 00c allowance "the orchestrator may create branches and worktrees until 00d's scripts exist" is closed. The git guard now denies `git worktree add|remove|move`, `git checkout -b/-B/--orphan`, `git switch -c/-C/--orphan`, `git branch <new>` and `git stash branch` to every agent, the orchestrator included (rule `worktree-via-make`); the denial points to `make task-up` / `make task-down` ([ADR 0011](0011-worktree-stacks-and-port-slots.md)).

- **Orchestrator make targets.** `guard-config.json` → `git_guard.make_targets` lists `merge-ff`, `task-up`, `task-down`, `task-list`, `task-clean`, `queue` and `queue-status`, each with its rule, script, and the `VAR=value` words it takes (required, optional, value patterns). Each is allowed only as `make <target>` plus exactly those words, with no wrapper, no inline or `env` assignment and no variable assigned, exported or sourced earlier in the same command (so `QUEUE_GATE_CMD` or `FORCE` can't be slipped in). Subagents never run them. The recipes' scripts (`merge-ff.sh`, `task_stack.py`, `merge_queue.py`) are never executed directly, including through a python interpreter or `uv run python`; reading them is fine. Tests pin each recipe to its script and keep the TASK patterns equal to the script's.
- **Switching** to an existing branch (`git switch <branch>`, `git checkout <branch>`) stays allowed for the orchestrator: it creates nothing, and committing on `main` stays denied. Subagents still may not switch at all.
- The scripts run `git worktree`, `git rebase` and `make merge-ff` themselves; the guard does not see inside a recipe (a known limit), which is why the recipes and scripts are edit-protected and the shapes are exact.

## Update 2026-11-22: 00d review hardening

- **Exact landing.** `make merge-ff` takes an optional `EXPECT=<sha>` (guard pattern `^[0-9a-f]{40}$`): the script refuses unless the branch tip is exactly that commit and moves `main` to it. The merge queue always passes the SHA it gated, so a commit added to the branch after the gate never lands.
- **More ways of running a make-only script are denied:** `uv run <script>`, `uvx <script>`, and a python interpreter or shell reading code from stdin while the command names one of the scripts (`python3 - < f`, `python3 < f`, `cat f | python3`, `bash < f`, `python3 <<< "$(cat f)"`). A heredoc fed to python is data and stays allowed.
- **Known limit:** a script copied or renamed and then run (`cp scripts/merge_queue.py q.py && python3 q.py`) is not recognised; the guard knows only the three basenames. So the queue itself no longer trusts its environment: it takes no gate or codegen command from variables (`QUEUE_GATE_CMD`/`QUEUE_CODEGEN_CMD` are gone) and runs `main`'s committed `scripts/check.sh` against the task worktree, never the branch's copy ([ADR 0012](0012-merge-queue-steps-and-failure-handling.md)). A rogue copy can still skip the gate, but only by running code the guard would deny by name, and it cannot weaken the gate that the real queue runs.
- **`.gitattributes` is edit-denied** too: it sets `merge=union` on the ADR index, which the queue relies on.

## Update 2026-11-23: agents can run `make gate`

The owner's git-ignored `.claude/settings.local.json` lists `make gate` under `sandbox.excludedCommands`, so an agent session can run the full gate. Docker image pulls and Chromium need to leave the sandbox.

- **Bare command only.** The exclusion matches only the bare command. Run exactly `make gate`: no `cd ... &&`, no redirection, no wrapper. Compound forms stay sandboxed and fail (x509 OSStatus -26276 on the registry, Chromium MachPort permission denied).
- **One run at a time.** Two `make gate` runs in one checkout share `.gate/` and the `projector-gate` Compose project, and corrupt each other.
