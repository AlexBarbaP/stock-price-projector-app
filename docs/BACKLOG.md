# Backlog

The ordered list of specs for the ETF sell-planning app, with their dependencies and readiness. The specs come from the four PRDs in [`docs/prd/`](prd/).

**This file is the single source for each spec's status and readiness.** Spec files hold content and stable dependencies only. When a spec moves forward (grilled → approved → planned → building → done), update its row here.

Build order: first **the system that builds the app** (Foundation, 00a–00e, built under supervision), then **the app** (01–12, High-autonomy runs).

## Readiness attributes

| Attribute | Values | Meaning |
| --- | --- | --- |
| Status | `draft` → `grilled` → `approved` → `planned` → `building` → `done` | Where the spec is in the flow `/spec` (grill + to-spec) → owner approval → `/plan` (to-tickets) → `/build`. Every spec below starts as a `draft` synthesised from the PRDs; none has been grilled yet (W2). |
| Readiness | `ready-to-grill`, `waiting-on-deps`, `needs-input` | `ready-to-grill`: all blocking specs are at least `approved`, so its grill can start. `waiting-on-deps`: a blocking spec isn't there yet. `needs-input`: something only the owner can provide is missing (see Inputs). A spec may be `ready-to-grill` before its blockers are `done`, but `/build` starts only when they are `done`. |
| Mode | `supervised`, `high` | `supervised`: built sequentially in a session the owner watches (W26). `high`: built unattended by `/build` (W1). |
| Complexity | `standard`, `complex` | `complex` tasks run their implementer on Opus (W12): projection maths, authentication, merge-queue tooling. |
| UI / Schema | ✓ or blank | Whether the spec touches the UI or changes the database schema. Feeds the in-flight limits (W9: at most 1 UI task and 1 schema task in flight). |

## Prerequisites (before 00a's grill)

These are Rollout step 1 in the agentic workflow PRD. They aren't specs.

| # | Item | Who | State |
| --- | --- | --- | --- |
| P1 | `git init` in this folder, first commit holding the PRDs, specs and this backlog | Agent, with the owner's OK | Open |
| P2 | Private GitHub repository created and added as `origin` | Owner | Open |
| P3 | Docker + Compose, uv, pnpm, Node 26, Python 3.14, make and the Playwright browsers installed on the Mac | Owner | Open (to be checked) |
| P4 | `/setup-matt-pocock-skills` configured with a local-files tracker (specs in `docs/specs/`, plans in `docs/plans/`) | Owner + agent | Open |

## The backlog, in build order

| Order | Spec | Covers (PRD refs) | Depends on | Mode | Complexity | UI | Schema | Status | Readiness | Inputs needed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | [00a Walking skeleton](specs/00a-walking-skeleton.md) | A1–A3, A8, A9, A10, A11, A12, A14 (logs, health), A15 (docs), Q9 ADR, S8, stack runtime + make up/down/dev/codegen/db-* | P1–P4 | supervised | standard | ✓ | ✓ | draft | ready-to-grill | — |
| 2 | [00b Quality gates](specs/00b-quality-gates.md) | Q1–Q6, Q10–Q14, A4–A6 + A8–A10 as architecture tests, P1 harness, P2, S4–S6, W23, W25, done check, `make check`, `make gate` | 00a | supervised | standard | | | draft | waiting-on-deps | — |
| 3 | [00c Agent guardrails](specs/00c-agent-guardrails.md) | W8, W21, W22, W24, W25 | 00a | supervised | standard | | | draft | waiting-on-deps | — |
| 4 | [00d Worktree stacks and merge queue](specs/00d-worktree-stacks-merge-queue.md) | W5–W7, W10, W19, merge-queue machinery | 00b, 00c | supervised | complex | | | draft | waiting-on-deps | Owner choice: queue as script or long-running process |
| 5 | [00e Project skills and orchestration](specs/00e-project-skills-orchestration.md) | W1–W4, W9, W11–W18, W20, R1–R4, Q7, Q8, `.backlog/` | 00d | supervised | complex | | | draft | waiting-on-deps | — |
| — | **Start gate: Spec 00 "Foundation" done (00a–00e all `done`, every guard's test passing). High runs begin.** | | | | | | | | | |
| 6 | [01 Account and access](specs/01-account-access.md) | F1–F4, S1–S3, app shell + Dashboard and Settings shells, e2e journey 1 | 00e | high | complex | ✓ | ✓ | draft | waiting-on-deps | — |
| 7 | [02 Domain events and notifications](specs/02-domain-events-notifications.md) | A7, F32, A14 (unhandled error → notification) | 01 | high | standard | ✓ | ✓ | draft | waiting-on-deps | — |
| 8 | [03 Symbols and market data](specs/03-symbols-market-data.md) | F5–F9, A13, A14 (job metrics), daily job scheduler + catch-up, F31 (price update, data-failure notification) | 02 | high | standard | ✓ | ✓ | draft | waiting-on-deps | List of the owner's ISINs/exchanges to try on Yahoo early |
| 9 | [04 Wallet: transactions and holdings](specs/04-wallet-transactions-holdings.md) | F10, F12 (manual add/edit/delete), F13, Wallet screen, Dashboard portfolio-value tile | 03 | high | standard | ✓ | ✓ | draft | waiting-on-deps | — |
| 10 | [05 Broker CSV import](specs/05-broker-csv-import.md) | F11, S7, Import screen | 04 | high | standard | ✓ | ✓ | draft | needs-input | Exact export formats (PRD open question) + anonymised DEGIRO and IBKR sample files |
| 11 | [06 Portfolio performance](specs/06-portfolio-performance.md) | F14 | 04 | high | standard | ✓ | | draft | waiting-on-deps | — |
| 12 | [07 Box 3 tax estimate](specs/07-box3-tax-estimate.md) | F15, Taxation context | 04 | high | standard | ✓ | ✓ | draft | waiting-on-deps | Box 3 rates per year to seed (deemed return, allowance, rate) |
| 13 | [08 Valuation and projections](specs/08-valuation-projections.md) | F16–F21, F35, model table, P1 timing test (wired), e2e journey 2, Dashboard labels tile | 03 | high | complex | ✓ | ✓ | draft | waiting-on-deps | — |
| 14 | [09 Model accuracy check](specs/09-model-accuracy.md) | F22, timing test extended | 08 | high | complex | ✓ | ✓ | draft | waiting-on-deps | — |
| 15 | [10 Withdrawal plan](specs/10-withdrawal-plan.md) | F23–F28, F12 (record-sale quick action), F35, e2e journey 3, Dashboard plan + yearly-progress tiles | 04, 08 | high | complex | ✓ | ✓ | draft | waiting-on-deps | Owner choice: default valuation scaling (PRD open question, F25) |
| 16 | [11 Plan outcomes: baseline and longevity](specs/11-plan-outcomes.md) | F29, F30, timing test extended | 10 | high | complex | ✓ | | draft | waiting-on-deps | Owner choice: year-end summary screen or not (PRD open question) |
| 17 | [12 Daily recalculation and alerts](specs/12-daily-recalculation-alerts.md) | F28 (daily trigger), F31 (recalculation + limit-price, label-change, new-month alerts), hybrid-cache precompute | 10, 09 | high | standard | | ✓ | draft | waiting-on-deps | — |
| — | [99 Deployment hardening](specs/99-deployment-hardening.md) | H1–H5 | 01 | high | complex | ✓ | ✓ | draft | parked | Not scheduled. Required only before the app is ever deployed. |

### Swaps allowed in the order

The order above is a recommendation. The dependency graph allows these changes without breaking anything:

- **05 waits for its input.** Nothing depends on 05, so if the sample files aren't ready, 06, 07 and 08 go ahead and 05 lands later.
- **08 can move up** right after 03, because valuation needs only price history, not the wallet.
- **06 and 07** are independent of each other and of 08.

## Dependency graph

```mermaid
graph TD
  P[Prerequisites P1–P4] --> 00a
  00a --> 00b
  00a --> 00c
  00b --> 00d
  00c --> 00d
  00d --> 00e
  00e --> G{{Start gate: Foundation done}}
  G --> 01
  01 --> 02
  02 --> 03
  03 --> 04
  03 --> 08
  04 --> 05
  04 --> 06
  04 --> 07
  08 --> 09
  04 --> 10
  08 --> 10
  10 --> 11
  10 --> 12
  09 --> 12
  01 -.-> 99[99 Deployment hardening — parked]
```

## Cross-cutting rules every app spec carries

So they aren't repeated in full in each spec:

- **F34:** desktop browser only.
- **F35:** every screen showing targets or plans carries the "estimates, not investment advice" notice.
- **F36:** every page usable in under 1 s.
- **F4 / S3:** every new endpoint requires a session, and the API test that checks every endpoint covers it.
- **A11 / A12:** no business logic in the UI; every new endpoint goes into the committed `openapi.json` and the generated client.
- **Settings belong to their module.** Each spec adds its own section to the Settings screen that 01 creates.
- **The Dashboard is a shell from 01.** Each spec that owns a Dashboard item adds its own tile (04 portfolio value, 02 unread notifications, 08 labels, 10 this month's plan and yearly progress).

## Requirement coverage

Every numbered requirement in the PRDs maps to a spec:

| PRD | Requirements → spec |
| --- | --- |
| Functionality | F1–F4 → 01 · F5–F9 → 03 · F10, F12 manual, F13 → 04 · F11 → 05 · F12 quick sale → 10 · F14 → 06 · F15 → 07 · F16–F21 → 08 · F22 → 09 · F23–F28 → 10 · F29–F30 → 11 · F31 → 03 + 12 · F32 → 02 · F33 → 01 (shells) + owning specs · F34–F36 → all |
| Agentic workflow | W1–W4, W9, W11–W18, W20 → 00e · W5–W7, W10, W19 → 00d · W8, W21, W22, W24 → 00c · W23, W25 → 00b (+ each guard's own spec) · W26 → this backlog's Foundation split |
| Architecture | A1–A3, A8–A12, A14 (logs, health), A15 → 00a · A4–A6 enforced → 00b · A7 → 02 · A13, A14 (job metrics) → 03 · Q1–Q6, Q10–Q14 → 00b · Q7, Q8 → 00e · Q9 → 00a · P1 → 00b, 08, 09, 11 · P2 → 00b · S1–S3 → 01 · S4–S6 → 00b, 00c · S7 → 05 · S8 → 00a · H1–H5 → 99 · R1–R4 → 00e |
| Stack | Runtime, versions, Compose, make targets except check/gate → 00a · `make check` / `make gate` and gate implementations → 00b · Sandbox → 00c · Worktree stacks, merge queue → 00d |

## Open questions still in the PRDs

| Question | Source | Resolved in |
| --- | --- | --- |
| Which exact DEGIRO and IBKR export formats? | Functionality PRD | 05 grill |
| Default valuation scaling for the withdrawal plan (F25)? | Functionality PRD | 10 grill |
| A year-end summary screen beyond F29? | Functionality PRD | 11 grill |
| Merge queue as a script or a long-running process? | Agentic workflow PRD | 00d grill |
| Dashboard warning when the last backup is older than N days? | Stack PRD | Leftover. Not in any spec yet. |
| Tailscale or public host with TLS when deployed? | Stack PRD | 99, when unparked |
