# Agentic Workflow — PRD

How AI agents build this app: one level of autonomy (High), Matt Pocock's skills flow, and the guardrails that make running unattended safe

Nov 22, 2026 · @Alex

Adapted from the generic [Agent Workflows PRD](../../resources/agentic-workflows-prd.md). This project is built by one person (the owner) at **High autonomy only**, committing straight to `main`, without PRs, CI or an issue tracker.

## Parameters

This table is the single source for these values. The architecture and stack PRDs refer to it rather than repeating them.

| Parameter | Value |
| --- | --- |
| Integration branch | `main` (local; the owner pushes to the private GitHub repo by hand) |
| Tasks in flight | 3 at most |
| Of those, touching the UI | 1 at most |
| Of those, changing the database schema | 1 at most |
| Milestone size | About 2,000 changed lines, not counting tests and generated code |
| Review-and-fix rounds per task | 2 |
| Merge-queue repair rounds | 2 |
| Subagent silence timeout | 1 hour |
| N+1 repeat threshold | 3 runs of one query shape per request or use case |
| Projection timing | A live projection (four models, Max period, longest window, accuracy and Monte Carlo included) finishes in under 1 s on a 30-year fake price series |
| Product latency target | Pages usable in under 1 second (F36 in the functionality PRD, not the build) |
| Coverage, backend | 80% branch, one run over unit and integration tests |
| Coverage, frontend | 70% line |
| Mutation kill rate | 70% on changed backend domain code |
| Sensitive data | Real broker exports (account numbers, holdings, amounts), API keys, the owner's credentials |
| Identifier patterns | IBANs, broker account numbers, e-mail addresses |
| Allowed hosts | Package registries (PyPI, npm), Docker Hub / GHCR, GitHub (read only), the Anthropic API, Yahoo Finance (only to record adapter responses) |
| Leftover auto-plan limit | About 200 changed lines, no schema change, no new dependency |
| Start gate | Spec 00 "Foundation" is complete before any High run |

## Summary

Software is built AI-first and as autonomously as the guardrails allow. The owner grills and approves each spec and its plan. After that, an orchestrator agent builds the whole spec unattended. It runs up to three tasks in parallel, each in its own git worktree with its own docker-compose stack, and lands them one at a time on `main` through a local merge queue. The owner is involved again only at a **hard stop**, which pauses the run, and decides when to push.

Because nobody reviews the code before it reaches `main`, the build itself does the gatekeeping. Every task passes TDD, an independent AI review, the done check and the fast gate before it lands. Every milestone gets one more fresh AI review (correctness and architecture) and passes the full gate (coverage, mutation, end-to-end, projection timing and missing-index checks) before the next milestone starts.

## Problem

Unattended agents produce a lot of working code quickly, but left unchecked:

- **Collisions.** Parallel agents step on each other's branches, databases and ports.
- **Unowned decisions.** An agent quietly drops stored data or adds a dependency or a paid service.
- **Scope creep.** Reviews and work found along the way grow a task without end.
- **Late problems.** With no PR review and no CI, N+1 queries, weak tests and wrong maths would reach `main` unseen.
- **Leaks.** Real broker exports and API keys could end up in the repository or in an agent's reach.

## Goals and non-goals

### Goals

1. Once a spec and its plan are approved, the agents build it to the end without the owner, except at hard stops.
2. Parallel tasks never clash, and nobody merges by hand.
3. Nothing lands on `main` without TDD, an independent review, the done check and the fast gate. No milestone ends without the full gate.
4. N+1 queries, missing indexes, slow projections and weak tests on the domain fail the build.
5. Scope stays fixed to the spec. Found work becomes a leftover. Only small, safe leftovers are planned automatically.
6. Agents can't push, can't write outside their worktree, can't read secrets, and can reach only the allowed hosts.

### Non-goals

- **Low and Medium autonomy.** This project runs at High only.
- **Pull requests, CI and an issue tracker.** Work lands on `main` through the local merge queue. All gates run on the owner's machine.
- **Pushing and deploying.** Agents never push or deploy. The owner pushes to GitHub by hand.
- **Other people.** There are no reviewers or product owners. The owner is the only person involved.
- **Remote or cloud agents.** Agents run on the owner's Mac.

## Who it is for

| Who | Role |
| --- | --- |
| The owner | Grills and approves every spec and plan, answers hard stops, pushes to GitHub, and decides on large leftovers. |
| Orchestrator agent (Opus) | Runs `/build`: schedules the task graph, launches subagents, feeds the merge queue, plans small leftovers, writes the reports. |
| Subagents | Explorer, implementer, reviewer, documentation writer and merger. Each starts with a fresh context and only the tools its role needs. |

## The flow

The skills come from Matt Pocock's plugin (`mattpocock-skills`). Thin project skills wrap them, because his skills expect an issue tracker and this project keeps specs and plans as files instead.

| Step | Command | Wraps | Output | Who |
| --- | --- | --- | --- | --- |
| 1 | `/spec` | `grill-with-docs` → `to-spec` | `docs/specs/NN-name.md`, glossary and ADR updates, test seams agreed with the owner | Owner + agent |
| 2 | `/plan` | `to-tickets` | `docs/plans/NN-name.md`: task graph with blocking edges, milestones, acceptance criteria and complexity per task | Owner + agent |
| 3 | Approval | — | The owner approves the spec and the plan explicitly | Owner |
| 4 | `/build` | `implement-spec`, adapted | Tasks land on `main` one by one through the merge queue | Agents, unattended |
| 5 | `/milestone` | `code-review` (correctness and architecture) + full gate | Milestone report, with failures turned into fix-forward tasks | Agents, unattended, run by `/build` at each milestone end |
| 6 | `/status` | — | Progress, parked tasks, leftovers, gate results | Anyone |
| 7 | End of spec | `retro` | End-of-spec report and suggested improvements to the environment | Agent; the owner reads it |

### One task, step by step

1. The orchestrator picks a task from the ready frontier: every task whose blockers have all landed, within the in-flight limits.
2. It creates a worktree and branch from `main` and starts that worktree's compose stack.
3. A fresh **implementer** builds the task with `/tdd`, at the seams the spec agreed. The model is Sonnet, or Opus if the plan marks the task complex.
4. A fresh **reviewer** (Opus, read only) runs `/code-review` on the task's diff along two axes: Standards and Spec. There are at most two review-and-fix rounds. A re-review may block only on an unfixed finding, a regression or an unmet acceptance criterion. Everything else becomes a leftover.
5. A **documentation writer** adds or updates ADRs and the user manual. The done check must pass.
6. The task enters the **merge queue**: rebase onto `main`, regenerate derived files, renumber clashing ADRs, run the fast gate, fast-forward `main`. A failing task gets two automatic repair rounds, then is parked.
7. The worktree and its stack are removed.

## Requirements

| # | Area | Requirement |
| --- | --- | --- |
| W1 | Level | Every build runs at High. There's no Low or Medium mode. |
| W2 | Spec | Every spec is grilled with the owner (`grill-with-docs`) and written with `to-spec`, including the test seams. No build starts from a spec the owner hasn't approved. |
| W3 | Plan | Every plan is a committed file holding the task graph, blocking edges, milestones, acceptance criteria and a complexity mark for each task. The owner approves it before `/build`. |
| W4 | Files | Specs (`docs/specs/`), plans with their decision logs (`docs/plans/`), ADRs (`docs/adr/`), `docs/GLOSSARY.md` and the user manual are committed. `.backlog/` is gitignored and holds leftovers, parked tasks and run state. |
| W5 | Branches | Only the orchestrator creates task branches and worktrees, from `main`. Subagents never create, delete or switch branches. |
| W6 | History | Rebase and fast-forward only: no merge commits on `main`. Automated rebases run with rerere off. |
| W7 | Landing | Tasks land on `main` only through the local merge queue, one at a time. Nobody lands by hand. |
| W8 | Push | Agents never push. The owner pushes `main` to the private GitHub repository by hand. Agents hold no GitHub write credentials. |
| W9 | Parallelism | At most 3 tasks in flight, at most 1 touching the UI and at most 1 changing the database schema. |
| W10 | Stacks | Each worktree has its own docker-compose project (name, database volume, free ports from a script). It's torn down when the task lands or is abandoned. |
| W11 | Roles | Each stage gets a fresh subagent with only its role's tools: explorer, implementer, reviewer, documentation writer, merger. The reviewer never edits. The implementer never writes ADRs. Subagents talk through pointers (spec, plan, commits), not copied text. |
| W12 | Models | Orchestrator and reviewers run on Opus. Implementers run on Sonnet by default and on Opus for tasks the plan marks complex (projection maths, authentication, merge-queue tooling). Explorers and documentation writers run on Haiku or Sonnet. Fable is never used. |
| W13 | Silence | A subagent with no output for 1 hour is replaced by a fresh one. |
| W14 | Hard stops | A destructive migration (drop, rename or rewrite stored data, or a backfill), or a new dependency or external service not named in the stack PRD, **pauses the whole run**. The question is written to `.backlog/`, and the owner gets a notification and answers in the orchestrator session. Additive migrations already shaped in the spec don't stop the run. |
| W15 | Decisions | Every question an agent answers itself goes into the plan's decision log: question, options, choice, reason. A choice significant enough to be an architecture decision also becomes an ADR. |
| W16 | Scope | Found work becomes a task only if the spec's acceptance criteria need it. Everything else is a leftover in `.backlog/`. |
| W17 | Leftovers | The orchestrator plans leftovers within the auto-plan limit (about 200 lines, no schema change, no new dependency) into a cleanup milestone at the end of the spec. Larger ones are listed in the end-of-spec report for the owner. |
| W18 | Review | Per task: a two-axis `/code-review` with at most 2 rounds. Per milestone: one fresh reviewer that didn't build the change runs `/code-review` over the whole milestone diff, for correctness and architecture fit (DDD and hexagonal, glossary terms). Its findings become fix-forward tasks. |
| W19 | Queue failure | A task still failing after 2 repair rounds is parked with its failure details. Tasks that depend on it wait. Independent tasks continue. It's reported at the end of the spec. |
| W20 | Milestones | Tasks are grouped into milestones of about 2,000 changed lines, not counting tests. The next milestone starts only after the full gate passes or its failures land as fix-forward tasks. |
| W21 | Sandbox | Agents run on the owner's Mac inside Claude Code's sandbox: writes allowed only in the agent's worktree, network limited to the allowed hosts. |
| W22 | Hooks | Small tested hooks deny writes outside the worktree, deny `git push`, branch deletion and history rewrites of `main`, deny reading `.env`, `~/.ssh` and other credential stores, and take a merge-queue ticket when a task commits with its done check passing. Hooks never run heavy checks. |
| W23 | Data | Fixtures, seeds and recorded API responses hold fake data only. Broker-export fixtures are anonymised copies of the real formats. A test fails on any value shaped like an IBAN, broker account number or e-mail address that isn't on the fake list. Real exports live in a gitignored folder. |
| W24 | Secrets | No secret in the repository, ever. API keys live in a gitignored `.env`. A secret-scan hook blocks any commit containing a secret. |
| W25 | Guardrails | Every rule a machine can check is checked by a machine, and each guard has a test proving it bites. |
| W26 | Bootstrap | Spec 00 "Foundation" builds the machinery (hooks, sandbox settings, worktree stacks, merge queue, gates, done check, project skills) and the app skeleton. It's grilled and planned like any spec but built sequentially in a supervised session. High runs start at spec 01. |

## Performance

These rules apply to the app's relational database and its ORM or query layer.

### Coding rules

- No query inside a loop, and no lazy loading. Lazy loading is switched off, and a test proves it.
- Reads use projections into result types without change tracking, rather than long chains of eager loads.
- Every list endpoint is paginated with a maximum page size. No query is unbounded.
- A query on a new access path comes with its index, in the same migration.
- Projection maths runs on price series loaded in a single query per symbol and period, never one query per day.

### Gates

| Gate | How it works | When |
| --- | --- | --- |
| N+1 detector | A database interceptor fails any test where one query shape runs more than 3 times in one request or use case. | Per task |
| Missing index | Every query is explained against the small seed. A filter or join column without an index fails. | Per milestone |
| Projection timing | One test checks that a live projection on a 30-year fake price series finishes in under 1 s. A miss is fixed forward before the next milestone. | Per milestone |

Each milestone report shows the projection timing.

## Tests and the done check

### Test gates

| Kind | Gate |
| --- | --- |
| Backend, unit and integration (real database) | 80% branch coverage, measured in one run |
| Frontend | 70% line coverage |
| Architecture | Always run. Every module-boundary rule is a test. |
| Mutation | 70% of mutants killed in changed backend domain code |
| Parser | Every supported broker export format has anonymised sample-file tests |
| End-to-end | Critical user journeys only, one per test file, run one at a time |

Tests follow `/tdd`: they check behaviour through public interfaces at the seams agreed in the spec, with expected values from an independent source (worked examples, known-good literals) and never recomputed the way the code computes them.

### Two levels of checking

- **Fast gate, per task, in the merge queue:** affected tests, lint (including the linter's security rules), type check, architecture tests, N+1 checks, secret scan, done check. No mutation.
- **Full gate, per milestone:** all tests, coverage gates, mutation testing on the milestone's changes, end-to-end journeys, the projection timing test, the missing-index check, and a dependency CVE report (listed, never blocking).

A check is suppressed only inline, with a comment giving the reason.

A failing gate is fixed forward with a new task, never by reverting work that already landed.

### Done check

A script, not a reviewer, fails a task when:

- user-facing code changed but the user manual didn't;
- no ADR was added or updated;
- the ADR index is out of date;
- the map from code areas to manual pages points at something that no longer exists.

The ways out are a reason stated in the commit message: "no ADR because …" or "no manual change because …".

## Machinery

Everything below is built by spec 00 and lives in the repository, except the backlog.

| Piece | What it does |
| --- | --- |
| Project skills | `/spec`, `/plan`, `/build`, `/milestone`, `/status`, each wrapping Matt Pocock's skills for a local-files workflow. `/setup-matt-pocock-skills` is configured with a local-docs tracker. |
| Merge queue | One per machine. It rebases each finished task onto `main`, regenerates derived files, renumbers clashing ADRs, runs the fast gate and fast-forwards. A failing task gets 2 repair rounds, then is parked. |
| Worktree stacks | A script gives each worktree its own compose project, database volume and free ports, and removes them when the task finishes. |
| Hooks | The tested guard scripts from W22 and W24. |
| Sandbox settings | Claude Code sandbox and permission settings with the network allowlist, committed in `.claude/settings.json`. |
| Gates | N+1 detector, missing-index check, small seed generator, projection timing test, coverage and mutation configuration, fake-identifier check, done check. |
| Backlog | `.backlog/` (gitignored): leftovers, parked tasks and questions, run state for each spec. |

## Rollout

| Step | What becomes available | Depends on |
| --- | --- | --- |
| 1 | Git repository, private GitHub remote, Matt Pocock's skills configured, repository layout (`docs/specs`, `docs/plans`, `docs/adr`, `docs/manual`, `docs/GLOSSARY.md`) | Agreement on this PRD |
| 2 | Spec 00 "Foundation" grilled, specified and planned | Step 1, plus the architecture and stack PRDs |
| 3 | Spec 00 built under supervision: app skeleton, compose stack, gates, hooks, sandbox, worktree stacks, merge queue, project skills | Step 2 |
| 4 | High runs, from spec 01 onward | Step 3, with each guard's test passing |

## Success measures

| Measure | Target |
| --- | --- |
| Commits on `main` that skipped the merge queue | None |
| Merge commits on `main` | None |
| Agent pushes to GitHub | None |
| N+1 queries found after a milestone completed | None |
| Projection timing test failing on `main` after a milestone | None |
| Tasks added beyond the spec's acceptance criteria (outside the leftover rule) | None |
| Secrets or real broker data in the repository | None |
| Hard stops per spec | Tracked. Many hard stops mean the spec left decisions open. |
| Parked tasks per spec | Tracked. A rising number means tasks are too big or the gates are flaky. |

## Risks, dependencies and open questions

### Risks

| Risk | Fallback |
| --- | --- |
| With no human code review, a wrong decision reaches `main` unnoticed. | Strong gates, an independent reviewer per task and per milestone, a decision log and ADRs the owner can skim, and fix-forward. |
| Authentication decisions aren't a hard stop, so agents decide them alone. | Security tests in the gates: password hashing, session expiry, access checks on every endpoint. The owner can make auth a hard stop later. |
| Security is deliberately thin while the app is localhost-only. | The architecture PRD lists the hardening required before deployment. Deploying is the owner's decision, never an agent's. |
| A long run stops when the Mac sleeps or closes. | Keep the machine awake during runs. |
| Three compose stacks plus agents exhaust memory. | 3 is a ceiling. Run fewer in parallel. Mutation runs only in the full gate. |
| Usage limits on the AI service cut runs short. | Model chosen per role, Sonnet by default for implementers, run state in `.backlog/` so `/build` can resume. |
| Without CI, `main` on GitHub could hold code that never passed the full gate, if the owner pushes in the middle of a milestone. | `/status` shows whether the last full gate passed on the current `main`. Push after a milestone. |
| Matt Pocock's skills change through automatic updates. | The project skills wrap them, and the plugin version can be pinned if an update breaks the flow. |

### Dependencies

- A private GitHub repository.
- Docker with docker-compose on the owner's Mac.
- Claude Code with sandboxing, hooks and the `mattpocock-skills` plugin.
- The architecture and stack PRDs, which set module boundaries, the ORM and the test tools the gates rely on.

### Open questions

- [x] Which mutation-testing and secret-scanning tools? Settled in the stack PRD: mutmut and gitleaks. No load testing.
- [ ] Does the merge queue run as a script called by the orchestrator, or as a long-running local process?
