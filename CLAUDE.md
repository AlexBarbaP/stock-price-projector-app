# CLAUDE.md

Personal web app that plans ETF sales for withdrawals. One user, runs on the owner's laptop. Read `docs/prd/` for the why and `docs/specs/` for the what. This file is the baseline for every agent; spec 00e adds the full workflow instructions.

## Layout

- `backend/`: FastAPI + Pydantic v2, Python 3.14, uv. A modular monolith (ADR 0001).
  - One module per bounded context, named exactly: `identity`, `marketdata`, `portfolio`, `taxation`, `valuation`, `withdrawal`, `notifications`.
  - Each module has `domain/`, `application/` (use cases, ports, published interface) and `adapters/` (inbound: HTTP, scheduler, CLI; outbound: database, APIs, CSV).
  - Cross-cutting application ports (e.g. `IdGenerator`) live in `backend/src/app/ports/`, not in the kernel or `platform`; their adapters live in `app/platform/`.
  - Shared kernel: only Money, Currency, ISIN, SymbolId, DateRange and the Clock port. Anything else needs an ADR.
  - Modules are generated from one module template; do not hand-build a module.
- `frontend/`: Vite + React + TypeScript strict, TanStack Router (code-based routes) and Query, Tailwind v4, shadcn/ui. pnpm. Generated API client in `src/api/generated/` (never edit; ADR 0006). Tests: Vitest + Testing Library (`make test-frontend`). Dev server proxies `/api` to `API_PORT`.
- Backend package: `backend/src/app/` (uv project; `make test-backend`). Cross-cutting HTTP plumbing lives in `app/platform/` (app factory, problem details, correlation-ID middleware, JSON logging, cursor page, async SQLAlchemy engine, health and system status); entrypoint `app.main:app`. Bounded-context modules sit beside it as `app/<module>/`, each with its own `migrations/` (Alembic env, schema = module name).
  - New module: `cd backend && uv run python -m tools.new_module <name>` (refuses to overwrite). Never edit one module's template output without changing `backend/tools/new_module.py`; a test compares them.
  - Migrate/seed: `make db-migrate` / `make db-seed` (`python -m app.platform.migrate|seed`, fixed order). Tables use `module_base` and `relationship` from `app.platform.persistence`.
- `docs/`: `specs/`, `plans/`, `adr/`, `manual/`, `GLOSSARY.md`, `context-map.md`, `prd/`, `BACKLOG.md`.

## Architecture rules

- Dependencies point inward: adapters -> application -> domain. The domain imports no framework, I/O, system clock or randomness.
- No cross-module imports except through the other module's published application interface. Side effects across modules go through domain events.
- One database schema per module, each with its own Alembic environment. No foreign keys, joins or queries across schemas. Relationships use `lazy="raise"`.
- One command changes one aggregate. Aggregates reference each other by ID only. Enforce invariants in constructors and methods; no public setters.
- Queries read projections into result types; commands load aggregates through repositories.
- The frontend holds no business logic and calls the API only through the generated client. No hand-written API types.

## Glossary rule

Domain types, methods and tests use the terms in `docs/GLOSSARY.md` as written. Need a new domain term? Add it to the glossary first. Keep `docs/context-map.md` current when events or relationships change. Record each architectural decision as an ADR in `docs/adr/` (template there) and add it to the index.

## Money and numbers

- Money is `Decimal` amount + `Currency` (ISO 4217). Never `float` where money is stored, summed or compared. Quantities and FX rates are `Decimal`.
- Model maths may use floats internally. Convert to `Decimal` once, at the use-case boundary.
- Rounding (ADR 0004, `app.shared_kernel.rounding`): money 2 dp, prices 4 dp, share quantities up to 6 dp, `ROUND_HALF_EVEN` only at the boundary when stored or shown.
- Time comes from the Clock port, IDs from the ID generator port (UUIDv7, application-level, not shared kernel). Never call `datetime.now()` or `uuid` in the domain.

## API conventions

- Resource-oriented REST under `/api/v1`. Code-first OpenAPI 3.1 generated from typed models, committed as `openapi.json`. Run `make codegen` after any API change and commit the diff.
- Errors are RFC 9457 problem details. Lists are cursor-paginated with a maximum page size. Validate input at the inbound adapter with typed request models.
- `/health/live` and `/health/ready` sit at the top level, unauthenticated, and are not in `openapi.json`.

## Logging

Structured JSON logs with a correlation ID per request. Never log secrets (passwords, hashes, session IDs, tokens) or financial values (amounts, prices, quantities, holdings).

## Make targets

Gate tiers and omissions: ADR 0007.

| Target | Purpose | Arrives |
| --- | --- | --- |
| `make up` / `make down` | Start or stop the Compose stack (db, api, web at `127.0.0.1:WEB_PORT`; api migrates on start); `ENV_FILE=...` overrides `.env` | 00a ticket 06 (done) |
| `make dev` | db in Compose; api `--reload` and Vite on the host (Vite on :5173) | 00a ticket 06 (done) |
| `make codegen` / `make codegen-check` | Regenerate `openapi.json` and the TS client; the check fails on any diff | 00a ticket 05 (done) |
| `make test-frontend` | Vitest | 00a ticket 05 (done) |
| `make db-migrate` / `make db-seed` | Per-module migrations in fixed order; small seed | 00a ticket 04 (done) |
| `make db-backup` / `make db-restore FILE=...` | Compressed `pg_dump -Fc` to `BACKUP_DIR`; restore with `pg_restore --clean` | 00a ticket 06 (done) |
| `make lint` | ruff check + format check, ESLint, Prettier check | 00b ticket 01 (done) |
| `make typecheck` | pyright strict (backend), `tsc` (frontend) | 00b ticket 01 (done) |
| `make hooks` | Install the pre-commit, post-commit and post-rewrite hooks (ruff, Prettier, gitleaks; merge-queue ticket, refreshed after rebase/amend), shared by all worktrees; needs `brew install gitleaks` | 00b ticket 01, 00c ticket 03 (done) |
| `make ready` | Mark this task branch's merge-queue ticket `ready: true`; refuses unless the ticket's head is the current HEAD, and refuses (naming the files) when HEAD would conflict with `main` (`git merge-tree`, git 2.38+). Last step of every task | 00c ticket 03, 13 docs task (done) |
| `make check` | Fast gate per task: lint, types, all tests, gitleaks, codegen no-diff; names the failing step. No `.env` or stack needed | 00b ticket 04 (done) |
| `make merge-ff BRANCH=<name> [EXPECT=<sha>]` | Fast-forward `main` to the branch tip (with `EXPECT`, only if the tip is exactly that SHA); refuses non-fast-forwards; never touches uncommitted work outside a checkout of `main`. The only allowed way to move `main` (orchestrator only) | 00c ticket 02 (done) |
| `make task-up TASK=<spec-id>-<NN>-<slug> SLOT=<1..3>` / `make task-down TASK=<spec-id>-<NN>[-<slug>] [FORCE=1]` | Create or tear down a task worktree stack (see "Task stacks"); `make task-list` / `make task-clean` show slots and drop stale ones (orchestrator only) | 00d ticket 01 (done) |
| `make queue` / `make queue-status` | Land ready merge-queue tickets one at a time (see "Merge queue"); last stdout line is a JSON summary; status shows tickets, parked tasks, the blocker and the lock holder (orchestrator only) | 00d ticket 02 (done) |
| `make gate` | `make check` with coverage, then Playwright (`frontend/e2e/`) against a throwaway Compose project, teardown, writes `gate-report.md` (git-ignored); once the owner applies `.backlog/13/owner-patches/04-gate-random-order.patch` it runs backend tests in random order (seed from `GATE_TEST_SEED` or random, echoed and in the report with a replay command; pytest-randomly is off by default via `-p no:randomly`, so `make check` keeps file order) | 00b ticket 04 (done), 13 ticket 04 |

## Backlog scripts

Stdlib Python 3.9, run with `python3`, no make target: `scripts/backlog.py` (plan parsing, run state, frontier, milestones), `scripts/backlog_check.py` (hard-stop and role checks on a task diff), `scripts/backlog_report.py` (leftovers, decisions, status, closing a spec). Run state is `.backlog/<spec-id>/`. Formats and rules: ADRs 0013 to 0017.

## Lint, types, hooks

- Backend: `cd backend && uv run ruff check . ../.claude/hooks ../scripts && uv run ruff format . ../.claude/hooks ../scripts` (rules in `pyproject.toml`, complexity max 10) and `uv run pyright` (strict, src + tests + tools + `.claude/hooks` + `scripts`). The guard hooks and `scripts/*.py` run under the system `python3`: stdlib only, Python 3.9 compatible (their `ruff.toml` and pyright `executionEnvironments` check them as 3.9). Fix types; where a third-party lib or deliberate bad input forces an ignore, use a narrow `# pyright: ignore[rule]` with a reason.
- Frontend: `pnpm --dir frontend run lint | format | format:check | typecheck`. The generated client is excluded.
- `make hooks` installs the git hooks (`.pre-commit-config.yaml`; `pre-commit` is a backend uv dev dependency). Fix hook failures; never `--no-verify` or `SKIP=`.
- Task branches are named `task/<spec-id>-<NN>-<slug>` (for example `task/00c-03-ticket-hook`). Every commit, rebase or amend on one writes or replaces a merge-queue ticket in the main repo's `.backlog/queue/<spec-id>-<NN>.json` (`ready: false`); finish a task with `make ready`. One branch per task id: a second branch with the same `<spec-id>-<NN>` does not overwrite the first branch's ticket (loud warning; `make ready` refuses). Format: [ADR 0008](docs/adr/0008-merge-queue-ticket-format.md). `main` and other branches write no ticket.

## Task stacks

`make task-up` (`scripts/task_stack.py`) creates `.worktrees/<spec-id>-<NN>/` on branch `task/<TASK>` from the tip of `main`, and writes its git-ignored `.env` from `.env.example`: `COMPOSE_PROJECT_NAME` and `DB_VOLUME` get the `-<spec-id>-<NN>` suffix, every `*_PORT` becomes default + 100 × slot (slot 0 is the owner's checkout; the gate keeps its 18xxx ports). It refuses a bad `TASK`, a slot outside 1–3, a used slot, an existing worktree or branch, and missing git hooks (`make hooks`); it runs `pnpm install` in the worktree and starts no stack. Hooks are shared from the common `.git/hooks`, so commits there write their ticket to the main checkout's `.backlog/queue/`. Slots live in `.backlog/slots.json` (flock on `.backlog/slots.lock`). `make task-down` stops a running stack (`docker compose down -v`), removes the volume, the worktree (refuses uncommitted changes or a parked ticket unless `FORCE=1`) and the slot; it never deletes the branch (the owner prunes landed `task/` branches; ADR 0011). Every tree-scanning tool ignores `.worktrees/` (`.gitignore`, ruff `extend-exclude`, pyright `exclude`, ESLint/Prettier ignores, Vitest `exclude`, `.gitleaks.toml`, the fake-identifier scan); pytest, import-linter, Playwright and the Docker build contexts never reach the repo root.

## Merge queue

`make queue` (`scripts/merge_queue.py`) holds an flock on `<git-common-dir>/merge-queue.lock` for the whole run (a second queue refuses at once; the OS frees the lock when the owner dies). It takes `ready: true` tickets oldest first, and for each: branch tip must equal `head_sha` (else `stale`, skipped) -> `git rebase main` in the task worktree with rerere off (re-marks the ticket ready after the post-rewrite hook withdrew it) -> `make codegen`, any diff committed on the task branch (`chore(queue): ...`) -> ADRs the task added whose number is already on `main` renumbered to the next free numbers, references in the task's added lines and the index rows fixed, committed (`docs(queue): renumber ADR ...`; `.gitattributes` union-merges `docs/adr/README.md`, so the index is then checked for duplicate numbers and dead links, failure kind `renumber`) -> the gate: `main`'s committed `scripts/check.sh` run against the worktree (`CHECK_ROOT`; never the branch's copy, and no variable overrides it) -> landing intent in the in-flight marker -> `make merge-ff EXPECT=<gated sha>` -> remove the ticket -> a JSON line in `.backlog/landing.log` (with `commits`, `gate: "pass"`) -> `make task-down` -> marker removed. A conflict (rebase aborted, files recorded), codegen failure (output stashed; the stash SHA is in `failure.stash`, repair with `git stash apply <sha>`), gate failure (rebased branch kept, output tail recorded) or dirty worktree writes `failure` into the ticket, `ready: false`, `attempt_count += 1`, and stops: any ticket with `attempt_count > 0` blocks the queue until it is repaired (commit, `make ready`) and lands, or fails a third time and moves to `.backlog/parked/` (worktree kept; the queue continues; a parked task's commits write no ticket); a blocker whose branch or worktree is gone is parked as `stale-blocker`. A queue fault (git step failing, `make merge-ff` refusing, branch moved during the gate) is an `error`: worktree restored, no attempt counted, run stops. `main` moves only via `make merge-ff`; `.backlog/queue-inflight.json` lets the next run finish a landing whose fast-forward happened, or abort a crashed run's rebase, stash its leftovers and resume that ticket. `make queue-status` is read-only (never takes the lock). Exit 0 unless blocked/needs repair (1), error (2) or lock held (3); `make` turns any failure into 2, so read the JSON summary (`landed`, `needs_repair`, `parked`, `stale`, `errors`, `blocked`, `blocked_by`, `lock_held`; ADR 0012).

## Versions and config

- Python 3.14 (`.python-version`), Node 26 (`.nvmrc`). `packageManager` (pnpm 12.21.0) is pinned in `frontend/package.json`; frontend dependencies are pinned exactly (TypeScript stays on 6.0.x until `@hey-api/openapi-ts` supports 7).
- Copy `.env.example` to `.env` (git-ignored). Compose project name, volume and ports come from the environment; do not hard-code them.

## Architecture tests

Design rules are machine-checked in the backend suite (`backend/tests/architecture/`). Do not weaken a rule to make code pass; fix the code.

- import-linter contracts (`[tool.importlinter]` in `backend/pyproject.toml`, run with `uv run lint-imports`): per-module layers (adapters, application, domain), pure domain and shared kernel, no `app.platform`/FastAPI in application, and modules import each other only through `application.api`. The block is generated by `tests/architecture/contracts.py`; a test keeps them equal.
- AST rules in `tests/architecture/rules.py`: pure-domain imports, no clock/randomness, shared-kernel allowlist, no `float` in the kernel (except `from_model_float`), no cross-schema references, query side imports no repository, no public setters (heuristic: no `@x.setter`, dataclasses `frozen=True`, no public `self.x =` outside `__init__`).
- `test_guards.py` plants a violation per rule in a temp package; `test_real_tree.py` runs the rules on `src/app`.

## N+1 detector and fake identifiers

- N+1 detector (`backend/tests/support/n_plus_one.py`, test support only): always on. An autouse fixture in `backend/tests/conftest.py` makes every test-client request one scope; a query shape (SQL with literals, params and IN-lists stripped) running more than 3 times (`REPEAT_THRESHOLD`) fails the test and names the shape. For a use case outside HTTP, wrap it: `with query_budget(): ...`. Fix the code (batch with an IN-list or join); never raise the threshold. Lazy relationship access raising is proven in `tests/test_persistence.py`.
- Fake identifiers (`backend/tests/guards/fake_identifiers.py`): fixtures, seeds, recorded responses, frontend test mocks and `.env.example` may hold no e-mail, IBAN or broker account number except on the committed list `backend/tests/guards/fake_identifiers.allow` (example.com/.org/.net and `.test`/`.invalid` e-mails pass by rule). Add a value there only if it is clearly fake.

## Agent hooks

Claude Code PreToolUse guards live in `.claude/hooks/` (stdlib Python 3.9+, run with `python3`, no app dependency): `write_guard.py` (writes outside the worktree, `cd` tracked), `secret_read_guard.py` (`.env*`, credential stores, `private/`) and `git_guard.py`, sharing one shell tokenizer in `_common.py`. One dispatcher, `guard.py`, runs all three in a single process per tool call (the only registered hook). One deny-list config, `.claude/hooks/guard-config.json`, is read by the hooks and by their tests in `backend/tests/guards/`.

Git rules (`git_guard.py`; every denial names its rule): no `git push` in any form; no deleting branches, tags or refs; no `--no-verify` (or `commit -n`), no `SKIP=`/`GIT_CONFIG_*` assignments and no `-c core.hooksPath`/alias tricks; no force (`branch -f`, `checkout -f`, `reset --hard`, `clean -f`, forced refspecs); nothing that moves or rewrites `main` (commit, merge, rebase, reset, cherry-pick, pull while on `main`; `update-ref`, `fetch . x:main`, `branch`/`checkout -B`/`rebase … main`). Only `make merge-ff BRANCH=<name> [EXPECT=<40-hex sha>]`, in exactly that shape, moves `main` (reading `scripts/merge-ff.sh` is fine; running it is not). No `gh` (except `gh --version`/`gh help`). No agent, the orchestrator included, creates or removes worktrees or branches with git (`worktree add|remove|move`, `checkout -b/-B/--orphan`, `switch -c/-C`, `branch <new>`, `stash branch`; rule `worktree-via-make`): the orchestrator uses `make task-up` / `make task-down` (ADR 0011). The orchestrator-only make targets (`merge-ff`, `task-up`, `task-down`, `task-list`, `task-clean`, `queue`, `queue-status`; `make_targets` in `guard-config.json`) are allowed only in their exact documented shape, with no wrapper and no variable assigned or exported in the same command; subagents never run them, and their scripts are never executed directly (nor via `uv run`/`uvx` or fed to an interpreter on stdin; copying or renaming a script first is a known limit, ADR 0009). The orchestrator may switch to an existing branch; subagents (hook input has `agent_id`) may not switch branches at all. Prefer `git -C <dir>` over `cd <dir> &&`: every `cd` target counts when checking for `main`. Hooks fail closed (`onFailure: "block"`).

`.claude/settings.json` (committed, ADR 0009/0010) registers the dispatcher hook, denies `git push` and edits of the guards, settings, `scripts/**`, `Makefile`, `.pre-commit-config.yaml`, `.git/hooks` and `.gitattributes`, and configures the sandbox (the owner has turned its filesystem layer off in user settings so worktrees work, ADR 0009 update; the guards are the write and read defence): shell writes only in the working directory, `$TMPDIR`, the uv/pnpm/pre-commit/Playwright caches and `.backlog/queue` when the filesystem layer is on; `.env.example` readable; network only to the hosts in `network_allowlist` of `guard-config.json`; the Docker socket and localhost allowed for testcontainers. Never edit the hooks or settings to get past a denial, and never retry outside the sandbox; report the blocker instead. Personal overrides belong in the git-ignored `.claude/settings.local.json`, which only the owner edits.

## Commits

Conventional commits: `type(scope): summary`, for example `feat(portfolio): record a sale`. Types: feat, fix, docs, refactor, test, chore, build. Say why in the body when it is not obvious. No hook enforces this.

## Agent skills

Matt Pocock's skills read these files (written as `/setup-matt-pocock-skills` would for a local tracker):

- Issue tracker: [docs/agents/issue-tracker.md](docs/agents/issue-tracker.md) (local files, no PRs)
- Triage labels: [docs/agents/triage-labels.md](docs/agents/triage-labels.md)
- Domain docs: [docs/agents/domain.md](docs/agents/domain.md)

## Workflow

`/spec` (grill, write the spec; row `grilled`) -> owner says "approved" -> `/plan` (plan folder; row `planned`; commit, `make ready`, `make queue`) -> `/build` (orchestrator; role agents implementer, reviewer, doc-writer; `make ready`, `make queue`) -> `/milestone` at each milestone end -> end-of-spec report and `retro`. `/status` shows where things are. If typing `/status` or `/plan` opens the Claude Code built-in, ask for "the project status skill" / "the project plan skill" instead (both are reachable through the Skill tool). The skills wrap Matt Pocock's and live in `.claude/skills/`.

- Conventional commits; glossary terms; never push; the orchestrator never commits on `main` (spec and plan files go through one docs task `<spec>-00-docs`, kept open from `/spec` to the end of `/plan`, then committed, `make ready` and `make queue` once; run-time additions through the closing task `<spec>-99-close`).
- Scope rule: work found along the way becomes a task only if the acceptance criteria need it; otherwise `python3 scripts/backlog_report.py leftover ...`.
- An agent that answers a question itself records it: `python3 scripts/backlog_report.py decision ...`. A decision worth an ADR also gets one.
- Hard stops (destructive migration, unlisted dependency or host) hold only that task and its dependents; the question goes to `.backlog/<spec-id>/hard-stops/` and the terminal. No push or macOS notifications.
- Models: orchestrator and reviewers Opus; implementer Sonnet (Opus for `complex` tasks); doc-writer Sonnet; explorer Haiku.

## Where things live

- Specs: `docs/specs/NN-name.md`. Plans: folder `docs/plans/<spec-id>-<name>/` with `plan.md` and `issues/NN-slug.md` tickets. Status and readiness: `docs/BACKLOG.md`. Run state (git-ignored): `.backlog/<spec-id>/`.
- Skills in `.claude/skills/`, role agents in `.claude/agents/`, tracker config in `docs/agents/`.
- Do not restructure existing specs, PRDs or the backlog unless the task is to edit them.
- User-facing changes update `docs/manual/` and its `code-area-map.md`.

## Off-limits

- `private/` is git-ignored and holds real broker exports in `private/exports/`. Never read, copy, print or commit anything from it. Tests use fake data only.
- Never commit `.env` or any secret.
