# Agent Workflows — Generic PRD

Three levels of AI agent autonomy for building software, and the rules every level shares

Nov 22, 2026 · @Alex

## Project parameters

Every value a team must set before adopting this PRD is a placeholder in the form `{{NAME}}`. Fill this table once; the rest of the document refers to it. The example column shows values one team used, as a starting point only.

| Placeholder | Meaning | Example |
| --- | --- | --- |
| `{{INTEGRATION_BRANCH}}` | The long-lived branch that milestones are merged into | `main` |
| `{{MAX_TASKS_HIGH}}` | Tasks in flight at once at High | 3 |
| `{{MAX_UI_TASKS_HIGH}}` | Of those, tasks touching the user interface | 1 |
| `{{MAX_SCHEMA_TASKS_HIGH}}` | Of those, tasks changing the database schema | 1 |
| `{{MILESTONE_MAX_LINES}}` | Size cap of a milestone pull request, excluding tests and generated code | 800 changed lines |
| `{{MAX_REVIEW_ROUNDS}}` | Review-and-fix rounds per task | 2 |
| `{{AGENT_SILENCE_TIMEOUT}}` | Time without output before an agent is replaced | 2 hours |
| `{{QUEUE_REPAIR_ROUNDS}}` | Automatic repair rounds for a task held in the merge queue | 2 |
| `{{N1_REPEAT_THRESHOLD}}` | Times one query shape may run in one request before the N+1 detector fails | 3 |
| `{{FULL_SCAN_ROW_LIMIT}}` | Table size above which a full scan fails the query-plan check | To be set |
| `{{REALISTIC_VOLUME}}` | Row counts of the production-like test dataset | Matching production's largest tables |
| `{{P95_BUDGET_MS}}` | Per-endpoint p95 latency budget on the realistic volume | 300 ms |
| `{{PRODUCT_LATENCY_TARGET}}` | Page-level target owned by product, not by the build | Under 1 second |
| `{{COVERAGE_CORE_BRANCH}}` | Branch coverage for unit, domain and application code | 90% |
| `{{COVERAGE_ADAPTER_LINE}}` | Line coverage for adapters, from integration tests only | 80% |
| `{{MUTATION_KILL_RATE}}` | Mutants killed in changed domain and application code | 80% |
| `{{SENSITIVE_DATA}}` | Data whose visibility only a person may change | National ID numbers, health or financial records |
| `{{IDENTIFIER_PATTERNS}}` | Value shapes that test data may contain only from the fake list | National ID, professional registry codes, e-mail addresses |
| `{{ALLOWED_HOSTS}}` | Network destinations the sandbox may reach | Package feeds, code host, issue tracker, model provider |
| `{{START_GATE}}` | Event after which the workflows must be in place | Before the first domain build |

## Summary

Software is built AI-first, in small and logically separate work items, as autonomously as the guardrails allow. That is not one setting: scaffolding a back-end module that tests fully verify can run for days without a person, while a change to authentication, a data migration or a screen cannot.

This PRD defines three levels of agent autonomy, which the engineer running the agents (the operator) picks per spec:

- **High.** Up to `{{MAX_TASKS_HIGH}}` tasks are built in parallel, each in its own git worktree. Agents answer their own questions and log every answer. They stop only on a short list of hard stops.
- **Medium.** One task at a time, end to end, moving on to the next on its own. Every open question and every piece of newly found work goes to the operator.
- **Low.** One task at a time, and the operator triggers each stage: implement, review, fix, document, open the pull request. A person merges every task.

All three levels share one set of rules: the same branches and pull requests with a human review before anything reaches `{{INTEGRATION_BRANCH}}`; a sandbox at every level; the same test gates; and performance enforced by the build, so N+1 queries and slow endpoints fail before review rather than after release.

## Problem

Autonomous coding agents can produce a lot of working code quickly, but left unconstrained they create problems a team then pays for:

- **Collisions.** Parallel agents step on each other's branches, databases and ports, and someone ends up merging by hand.
- **Unowned decisions.** An agent quietly decides on security, data migrations or public contracts, which no agent should decide alone.
- **Scope creep.** Reviews and found work grow a task without end.
- **Late performance problems.** N+1 queries and missing indexes pass review and surface as slow screens in production.
- **Leaks.** An agent with broad access can reach mail, chat, real personal data or production.

And the right amount of autonomy differs by kind of work: high for back-end and technical work that tests can verify, and continuous human review for anything with a user interface or a lasting consequence. One fixed setting is either too slow for the first or too risky for the second.

## Goals and non-goals

### Goals

1. The operator chooses how much autonomy each piece of work gets, and can lower it the moment work becomes risky.
2. Agents can build in parallel for days without clashing, and without anyone merging by hand.
3. Nothing reaches `{{INTEGRATION_BRANCH}}` without passing the full gate and a human review.
4. N+1 queries, missing indexes and slow endpoints fail the build, not a review and not production.
5. Scope stays fixed to the ticket: work found along the way is recorded, not silently built.
6. Agents cannot reach anything beyond what the task needs: no mail, no chat, no production.

### Non-goals

- **Deploying.** Agents never deploy. Releases stay with the CI server, the deployment tool and the people who promote builds.
- **Repository ownership and cross-team contribution rules.** Where several teams share a repository, those rules are agreed separately and take precedence.
- **Remote or cloud-hosted agents.** Agents run on operators' machines; running them remotely is a later step.

## Who it is for

| Who | Role in these workflows |
| --- | --- |
| Operators | A small group of engineers, chosen by engineering leadership. They grill and approve specs, pick the level, answer questions and own the run. |
| Milestone reviewers | An engineer who did not operate the run approves each milestone pull request. The code host's default reviewers apply. |
| Product owners | See one issue-tracker ticket per spec. The task list behind it stays with the operator. |

## The three levels

The level is set when a spec's build starts. The operator can switch it between tasks, never during one. The spec and its task breakdown are always worked out with a person, at every level; the levels govern the build only.

|  | High | Medium | Low |
| --- | --- | --- | --- |
| Tasks in flight | Up to `{{MAX_TASKS_HIGH}}`, at most `{{MAX_UI_TASKS_HIGH}}` touching the UI | 1 | 1 |
| Who starts each stage | The agent, task after task | The agent, task after task | The operator, stage by stage |
| Open questions | The agent decides and logs it; hard stops park the task | Asked to the operator; the run waits | Asked to the operator; the run waits |
| New work found | Needed for the ticket: added as a task. Not needed: added to leftovers | Asked to the operator | Asked to the operator |
| Task to spec branch | Landed by the merge queue | Landed by the merge queue | The agent opens a pull request; a person merges it |
| Rebase onto `{{INTEGRATION_BRANCH}}` | Daily, and before every milestone | Daily, and before every milestone | When the operator asks |
| Milestone to `{{INTEGRATION_BRANCH}}` | Pull request; a person merges it | Pull request; a person merges it | Pull request; a person merges it |

### What the levels are for

These are guidance, not rules the tooling enforces.

- **High:** back-end and infrastructure work that tests verify end to end. Scaffolding. Long specs left running over several days.
- **Medium:** ordinary feature work, and work with a user interface.
- **Low:** security and authentication, data migrations, public API and integration contracts, unfamiliar code, and an engineer's first weeks with the workflows.

### Hard stops at High

A High agent may decide anything inside the spec and the architecture decisions: internal design, naming, test structure, and the choice between equivalent implementations. Three kinds of decision are never its own:

1. **Security and access.** Authentication, authorisation, roles and permissions, audit logging, encryption of sensitive fields, and anything that changes who can see `{{SENSITIVE_DATA}}`.
2. **Schema and data migrations.** Any migration that drops, renames or rewrites stored data, and any data backfill. A purely additive migration is allowed once its shape is in the spec.
3. **Public APIs and contracts.** A new or changed versioned API, a message-bus event or command, or a contract with an external party.

When it hits one, the agent parks that task with its question written out. Tasks that depend on it wait; independent tasks carry on. The question waits in the operator's session.

### What a High run leaves behind

Every question a High agent answered itself is logged, with the question, the options, the choice and the reason. The log goes into the milestone pull request, and the reviewer accepts each entry or sends it back. A choice significant enough to be an architecture decision also becomes an ADR.

## Requirements

Nineteen requirements; A13 to A15 apply at High only, the rest at every level.

| # | Area | Requirement |
| --- | --- | --- |
| A1 | Levels | Three autonomy levels (High, Medium, Low), chosen by the operator per spec and switchable between tasks, never during one. |
| A2 | Spec | The spec and its task breakdown are always grilled with and approved by a person, at every level. No High run starts from an unreviewed spec. |
| A3 | Tickets | One issue-tracker ticket per spec. The spec lives in the repository. The task list that completes it, and the list of leftovers, stay with the operator and are not committed. |
| A4 | Branches | One spec branch per ticket, branched from `{{INTEGRATION_BRANCH}}`. One task branch per task. Only the operator's run creates branches; agents never do. |
| A5 | History | Rebase and fast-forward at every level, with no merge commits. Automated rebases run with rerere off. |
| A6 | Landing | At High and Medium, a local merge queue lands tasks on the spec branch one at a time. At Low, the agent opens a pull request and a person merges it. Nobody lands by hand. |
| A7 | Milestones | A spec's tasks are grouped into milestones when it is planned. Each milestone reaches `{{INTEGRATION_BRANCH}}` as one pull request of at most about `{{MILESTONE_MAX_LINES}}`, not counting tests and generated code. |
| A8 | Review | A milestone pull request needs the full CI gate, an AI review report, and approval from one engineer who did not operate the run. A person merges it. |
| A9 | Environments | A merge to `{{INTEGRATION_BRANCH}}` deploys to test; a person promotes a build further. Agents never deploy and hold no deployment or infrastructure credentials. |
| A10 | Sandbox | Every run, at every level, happens inside the project's devcontainer. It has no access to mail, chat, file sharing or production, network access only to `{{ALLOWED_HOSTS}}`, and tokens scoped to the job. |
| A11 | Data | Fixtures, seeds and recorded responses hold only fake people and fake organisations. A test fails on any value shaped like `{{IDENTIFIER_PATTERNS}}` that is not on the fake list. |
| A12 | Secrets | No secret in the repository, ever. Local development uses a secrets manager in dev mode or ignored environment files. |
| A13 | High | At most `{{MAX_TASKS_HIGH}}` tasks in flight, at most `{{MAX_UI_TASKS_HIGH}}` touching the UI, and at most `{{MAX_SCHEMA_TASKS_HIGH}}` changing the database schema. |
| A14 | High | Hard stops on security and access, schema and data migrations, and public contracts. The task is parked; independent tasks continue. |
| A15 | High | Every self-answered question is logged and listed in the milestone pull request for the reviewer to accept or return. |
| A16 | Scope | Found work becomes a task only if the ticket's acceptance criteria need it; everything else is a leftover, triaged into the issue tracker by the operator at each milestone. |
| A17 | Review loops | At most `{{MAX_REVIEW_ROUNDS}}` review-and-fix rounds per task. A re-review may block only on an unfixed finding, a regression or an unmet acceptance check. The rest goes to leftovers. |
| A18 | Agents | Each stage gets a fresh agent with only the tools its role needs (implementer, reviewer, documentation writer, explorer). The reviewer never edits; the implementer never writes the ADR. An agent silent for `{{AGENT_SILENCE_TIMEOUT}}` is replaced. |
| A19 | Guardrails | Every rule that a machine can check is checked by one, in tests and in the build, and each guard has a test proving it bites. |

## Performance

These rules apply at every level, to projects on a relational database accessed through an ORM or query layer.

### Coding rules

**Queries**

- No query inside a loop, and no lazy loading. Lazy loading is switched off, and a test proves it.
- Reads use projections into a result type without change tracking, rather than long chains of eager loads.
- Where the project separates read and write connections, reads use the read connection and writes the write connection.

**List endpoints**

- Every list endpoint is paginated with a maximum page size.
- No query is unbounded.

**Indexes**

- A query on a new access path comes with its index, in the same migration.

**Cross-module reads**

- In a modular codebase, reads across modules go only through a module's published API or its versioned views. No joins across another module's tables.

### Gates in the build

| Gate | How it works | Where it runs |
| --- | --- | --- |
| Query count | A database interceptor counts the SQL statements per request or use case. Every integration test of an endpoint asserts a maximum count. A new endpoint without one fails. | Per task, and in CI |
| N+1 detector | The same interceptor fails any test in which one query shape runs more than `{{N1_REPEAT_THRESHOLD}}` times in one request. It runs on every integration and end-to-end test, so it also catches N+1s nobody wrote a count for. | Per task, and in CI |
| Realistic volume | A generated dataset at `{{REALISTIC_VOLUME}}`, with fake data only. | CI |
| Latency budget | A load test for each endpoint the spec touches: p95 under `{{P95_BUDGET_MS}}` on the realistic volume. A miss blocks the milestone, unless the spec records an exception. | CI, per milestone |
| Query plans | Every new or changed query is explained against the seeded database. A full scan of a table larger than `{{FULL_SCAN_ROW_LIMIT}}`, or a missing index on a filter or join column, fails. | Per task on a small seed; CI on the full volume |

The latency budget guards against regressions in the team's own test environment. It is not a production promise: the page-level target (`{{PRODUCT_LATENCY_TARGET}}`) stays with the product targets.

Each milestone pull request shows the query counts and the p95 for every endpoint it touches.

## Tests and the done check

### Test gates

| Kind | Gate |
| --- | --- |
| Unit, domain and application | `{{COVERAGE_CORE_BRANCH}}` branch coverage |
| Integration, against a real database | Adapters: `{{COVERAGE_ADAPTER_LINE}}` line coverage, counted from integration tests only |
| Architecture | Always run. Every module-boundary rule is a test. |
| Mutation | At least `{{MUTATION_KILL_RATE}}` of mutants killed in changed domain and application code, and none surviving in access rules or policy |
| Contract | A contract test for every published API version and every message-bus event |
| End-to-end | Critical user journeys only, one per test file, run one at a time. Visual, theme, width and accessibility checks belong elsewhere. |

Coverage is gated per layer because one global number lets weakly tested adapters hide behind well-tested domain code.

### Two levels of checking

- **Per task, on the operator's machine.** A fast check selects only the tests affected by the change. It also runs lint, the architecture tests, the query-count and N+1 checks, the query plans on a small seed, and the done check. It runs no mutation and no load test.
- **Per milestone, in CI.** The full gate: all tests, the coverage gates, mutation testing on the change, contract tests, end-to-end journeys, the realistic-volume dataset, load tests and query plans. CI also runs it nightly on every open spec branch.

A failing gate is fixed forward with a new task, never by reverting work that already landed.

### Done check, from day one

A task is not done until its decisions are recorded and its visible change is documented. A script checks this, not a reviewer. It fails when:

- user-facing code changed but its manual guide did not;
- no architecture decision record was added or updated;
- the decision index is out of date;
- the map of code areas to guides points at something that no longer exists.

Changed endpoints also regenerate their API description. The ways out are a stated reason in the commit message: "no ADR because …" or "no manual change because …".

## Machinery

These pieces make the levels work. They live in the project repository and are built in the order of the rollout below.

| Piece | What it does |
| --- | --- |
| Commands | Spec, plan, build, level, sync, milestone and status. At Low, separate commands for implement, review, fix, document and pull request. Only the operator can start them. |
| Merge queue | One per machine, one queue per spec branch. It rebases each task, regenerates derived files, renumbers clashing ADRs, runs the affected checks and fast-forwards. A held task gets `{{QUEUE_REPAIR_ROUNDS}}` automatic repair rounds, then is parked. |
| Worktree stacks | Each worktree gets its own container stack, database, image tag and ports, so parallel tasks never share a database or a port. Finished stacks are cleaned up automatically. |
| Hooks | Small, tested scripts that enforce the rules mechanically: they deny writes outside a worktree, deny pushes to anything but the operator's own branches, and take a merge-queue ticket when a task is committed and its done check passes. They never run heavy checks. |
| Task files | Per spec, on the operator's machine and never committed: the task list with milestones and dependencies, the leftovers, the decision log, parked questions and run state. |

Because the task files are local, a spec belongs to one operator and one machine. Handing it over means handing over that folder. Milestone pull requests are the lasting record of decisions and leftovers.

## Rollout

The workflows are proven one task at a time before any agents run in parallel. All steps should be in place `{{START_GATE}}`.

| Step | What becomes available | Depends on |
| --- | --- | --- |
| 1 | Devcontainer, repository layout for specs, ADRs and manual, agent roles | Agreement on this PRD |
| 2 | Spec and plan commands, and the Low stage commands | Step 1 |
| 3 | Query-count assertions, N+1 detector, small seed, query-plan check, fast per-task check, done check | Step 1 |
| 4 | Hooks, worktree stacks and the merge queue | Steps 2 and 3 |
| 5 | Medium | Step 4 |
| 6 | High: parallel tasks, hard stops, decision log | Step 5 proven on at least one spec |
| 7 | Full CI gate: realistic volume, load tests, mutation, end-to-end | Step 3; runs alongside steps 4 to 6 |

The first builds are carried by the team's leads.

## Success measures

| Measure | Target |
| --- | --- |
| Milestone pull requests merged without the full gate and a human approval | None |
| Merge commits on spec branches and `{{INTEGRATION_BRANCH}}` | None |
| N+1 queries found after a milestone merged | None |
| Endpoints merged over their latency budget without a recorded exception | None |
| Self-answered decisions returned by reviewers | Tracked; a rising share means the level was too high for the work |
| Tasks added by agents beyond the ticket's acceptance criteria | None; they go to leftovers |
| Agent runs outside the devcontainer | None |

## Risks, dependencies and open questions

### Risks

| Risk | Fallback |
| --- | --- |
| A multi-day High run stops when the operator's machine sleeps or closes. | Keep the machine awake for the run. Move to a build machine or remote agents once that is possible. |
| Parallel container stacks exhaust a machine's memory. | Start with fewer tasks in flight; `{{MAX_TASKS_HIGH}}` is a ceiling. |
| Usage limits on the AI service cut runs short. | Parallelism capped; model chosen per role, not per run. |
| Milestone reviews pile up on a few reviewers. | Small milestones (A7); review load watched. |
| High agents choose badly and nobody notices until the milestone. | The decision log is reviewed per milestone; hard stops cover the costly decisions; the operator drops the level. |
| Only `{{MAX_SCHEMA_TASKS_HIGH}}` migration can be in flight per spec, which slows schema-heavy work. | Schema-heavy specs run at Medium or Low anyway. |

### Dependencies

- A code host that supports a rebase and fast-forward merge strategy and branch permissions per branch pattern.
- Architecture tests that encode the module boundaries.
- CI capacity for load tests and the realistic-volume dataset.
- Scoped code-host and issue-tracker tokens for the devcontainer.

### Open questions

- [ ] Does the code host offer a rebase and fast-forward merge strategy and per-pattern branch permissions?
- [ ] Can the CI server host the load tests and a database with the realistic-volume dataset?
- [ ] What are the thresholds for the query-plan check (`{{FULL_SCAN_ROW_LIMIT}}`) and the N+1 detector (`{{N1_REPEAT_THRESHOLD}}`)?
- [ ] Does any foundation work have to finish before the first High run, or only before domain building?
- [ ] Who are the first operators, and which first spec brings the workflows in at Low, then Medium, then High?
- [ ] May a user-interface task ever run at High, for example internal admin screens built without UX design? Or is UI work capped at Medium?
