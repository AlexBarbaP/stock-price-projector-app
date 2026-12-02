# Backlog

The ordered list of specs for the ETF sell-planning app, with their dependencies and readiness. The specs come from the four PRDs in [`docs/prd/`](prd/).

**This file is the single source for each spec's status and readiness.** Spec files hold content and stable dependencies only. When a spec moves forward (grilled → approved → planned → building → done), update its row here.

Build order: first **the system that builds the app** (Foundation, 00a–00e, built under supervision), then **the app** (01–12, High-autonomy runs).

Alongside the Foundation runs the **design track** (D00–D09): screen designs made with Claude as claude.ai Design artifacts and validated by the owner. **No screen is built before its design is `approved`.** Each UI app spec lists its designs as dependencies, so `/build` can't start it earlier. Design work needs no code, so it runs in parallel with the Foundation and should be ahead of 01 by the start gate.

## Readiness attributes

| Attribute | Values | Meaning |
| --- | --- | --- |
| Status | `draft` → `grilled` → `approved` → `planned` → `building` → `done` | Where the spec is in the flow `/spec` (grill + to-spec) → owner approval → `/plan` (to-tickets) → `/build`. Every spec below starts as a `draft` synthesised from the PRDs; none has been grilled yet (W2). |
| Readiness | `ready-to-grill`, `waiting-on-deps`, `needs-input` | `ready-to-grill`: all blocking specs are at least `approved`, so its grill can start. `waiting-on-deps`: a blocking spec isn't there yet. `needs-input`: something only the owner can provide is missing (see Inputs). A spec may be `ready-to-grill` before its blockers are `done`, but `/build` starts only when they are `done`. |
| Design status | `draft` → `designing` → `in-review` → `approved` | For design specs (D00–D09) only. `designing`: Claude is producing the artifact from the spec's prompt. `in-review`: the artifact link is in the spec and the owner is validating it against the spec's checklist (comments on the artifact, revisions). `approved`: the owner signed it off; the spec records the link and date, and the app specs it blocks may be built. |
| Mode | `supervised`, `high`, `with-claude` | `supervised`: built sequentially in a session the owner watches (W26). `high`: built unattended by `/build` (W1). `with-claude`: a design made interactively with Claude and validated by the owner. |
| Complexity | `standard`, `complex` | `complex` tasks run their implementer on Opus (W12): projection maths, authentication, merge-queue tooling. |
| UI / Schema | ✓ or blank | Whether the spec touches the UI or changes the database schema. Feeds the in-flight limits (W9: at most 1 UI task and 1 schema task in flight). |

## Prerequisites (before 00a's grill)

These are Rollout step 1 in the agentic workflow PRD. They aren't specs.

| # | Item | Who | State |
| --- | --- | --- | --- |
| P1 | `git init` in this folder, first commit holding the PRDs, specs and this backlog | Agent, with the owner's OK | Done |
| P2 | Private GitHub repository created and added as `origin` | Owner | Done |
| P3 | Docker + Compose, uv, pnpm, Node 26, Python 3.14, make and the Playwright browsers installed on the Mac | Owner | Done |
| P4 | `/setup-matt-pocock-skills` configured with a local-files tracker (specs in `docs/specs/`, plans in `docs/plans/`) | Owner + agent | Done |

## Design track (in parallel with the Foundation)

| Order | Design spec | Screens | Depends on | Blocks | Mode | Status | Readiness |
| --- | --- | --- | --- | --- | --- | --- | --- |
| D-1 | [D00 Design system](specs/D00-design-system.md) | Tokens, components, chart style, notice, layouts | — | D01–D09 | with-claude | approved | — |
| D-2 | [D01 Login and Register](specs/D01-login-register.md) | Register, Login, session expired | D00 | 01 | with-claude | approved | — |
| D-3 | [D02 App shell, Dashboard and Settings](specs/D02-shell-dashboard-settings.md) | Shell, finished Dashboard, all Settings sections | D00 | 01, 02, 03, 04, 07, 08, 10 | with-claude | approved | — |
| D-4 | [D03 Notifications](specs/D03-notifications.md) | Notifications list | D00, D02 | 02 | with-claude | approved | — |
| D-5 | [D04 Symbols search and basic Symbol](specs/D04-symbols-search-symbol-basic.md) | Symbols list/search, Symbol (price only) | D00, D02 | 03 | with-claude | approved | — |
| D-6 | [D05 Wallet](specs/D05-wallet.md) | Holdings, transactions, add/edit form | D00, D02 | 04 | with-claude | approved | — |
| D-7 | [D06 Import](specs/D06-import.md) | 5-step import | D00, D02 | 05 | with-claude | approved | — |
| D-8 | [D07 Performance and Box 3](specs/D07-performance-box3.md) | Wallet performance chart, Box 3 view | D00, D05 | 06, 07 | with-claude | approved | — |
| D-9 | [D08 Symbol valuation and accuracy](specs/D08-symbol-valuation.md) | Full Symbol screen: controls, bands, table, gauge | D00, D04 | 08, 09 | with-claude | approved | — |
| D-10 | [D09 Withdrawal plan and outcomes](specs/D09-withdrawal-plan.md) | Plan, record-sale sheet, baseline, longevity | D00, D02 | 10, 11 | with-claude | approved | — |

Design readiness: `ready-to-design` when every design it depends on is `approved`. D00 can start now. Reviewing D08 early is worth it: it's the most important screen and the spec most likely to change after seeing it.

## The backlog, in build order

| Order | Spec | Covers (PRD refs) | Depends on | Mode | Complexity | UI | Schema | Status | Readiness | Inputs needed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | [00a Walking skeleton](specs/00a-walking-skeleton.md) | A1–A3, A8, A9, A10, A11, A12, A14 (logs, health), A15 (docs), Q9 ADR, S8, stack runtime + make up/down/dev/codegen/db-* | P1–P4 | supervised | standard | ✓ | ✓ | done | — | — |
| 2 | [00b Quality gates](specs/00b-quality-gates.md) | Q3–Q6, Q10–Q12, A4–A6 + A8–A10 as architecture tests, P2, S4–S5, W23, W25, `make check`, `make gate` (lean scope: no mutation, coverage thresholds, missing-index, CVE, done check; P1 harness → 08) | 00a | supervised | standard | | | done | — | — |
| 3 | [00c Agent guardrails](specs/00c-agent-guardrails.md) | W8, W21, W22, W24, W25 | 00a | supervised | standard | | | done | — | — |
| 4 | [00d Worktree stacks and merge queue](specs/00d-worktree-stacks-merge-queue.md) | W5–W7, W10, W19, merge-queue machinery | 00b, 00c | supervised | complex | | | done | — | — |
| 5 | [00e Project skills and orchestration](specs/00e-project-skills-orchestration.md) | W1–W4, W9, W11–W18, W20, R1–R4, Q7, Q8, `.backlog/` | 00d | supervised | complex | | | done | — | — |
| — | **Start gate: Spec 00 "Foundation" done (00a–00e all `done`, every guard's test passing). High runs begin.** | | | | | | | | | |
| 6 | [01 Account and access](specs/01-account-access.md) | F1–F4, S1–S3, app shell + Dashboard and Settings shells, e2e journey 1 | 00e, D01, D02 | high | complex | ✓ | ✓ | done | waiting-on-deps | — |
| 7 | [02 Domain events and notifications](specs/02-domain-events-notifications.md) | A7, F32, A14 (unhandled error → notification) | 01, D02, D03 | high | standard | ✓ | ✓ | done | waiting-on-deps | — |
| 8 | [03 Symbols and market data](specs/03-symbols-market-data.md) | F5–F9, A13, A14 (job metrics), daily job scheduler + catch-up, F31 (price update, data-failure notification) | 02, D02, D04 | high | standard | ✓ | ✓ | done | waiting-on-deps | The owner pastes the ISINs when ticket 03-04 (probe) raises its hard stop |
| 9 | [04 Wallet: transactions and holdings](specs/04-wallet-transactions-holdings.md) | F10, F12 (manual add/edit/delete), F13, Wallet screen, Dashboard portfolio-value tile | 03, D02, D05 | high | standard | ✓ | ✓ | done | waiting-on-deps | — |
| 10 | [05 Broker CSV import](specs/05-broker-csv-import.md) | F11, S7, Import screen | 04, D06 | high | standard | ✓ | ✓ | done | waiting-on-deps | Anonymised samples: the owner runs the anonymiser (ticket 05-01) when tickets 05-06/07/08 raise their hard stop |
| 11 | [06 Portfolio performance](specs/06-portfolio-performance.md) | F14 | 04, D07 | high | standard | ✓ | | done | waiting-on-deps | — |
| 12 | [07 Box 3 tax estimate](specs/07-box3-tax-estimate.md) | F15, Taxation context | 04, D02, D07 | high | standard | ✓ | ✓ | done | waiting-on-deps | — (rates are entered by the owner in Settings, not seeded) |
| 13 | [08 Valuation and projections](specs/08-valuation-projections.md) | F16–F21, F35, model table, P1 timing test (wired), e2e journey 2, Dashboard labels tile | 03, D02, D08 | high | complex | ✓ | ✓ | done | waiting-on-deps | — |
| 14 | [09 Model accuracy check](specs/09-model-accuracy.md) | F22, timing test extended | 08, D08 | high | complex | ✓ | | done | waiting-on-deps | — |
| 15 | [10 Withdrawal plan](specs/10-withdrawal-plan.md) | F23–F28, F12 (record-sale quick action), F35, e2e journey 3, Dashboard plan + yearly-progress tiles | 04, 08, D02, D09 | high | complex | ✓ | ✓ | done | waiting-on-deps | — |
| 16 | [11 Plan outcomes: baseline and longevity](specs/11-plan-outcomes.md) | F29, F30, timing test extended | 10, D09 | high | complex | ✓ | | done | waiting-on-deps | — |
| 17 | [12 Daily recalculation and alerts](specs/12-daily-recalculation-alerts.md) | F28 (daily trigger), F31 (recalculation + limit-price, label-change, new-month alerts), hybrid-cache precompute | 10, 09 | high | standard | ✓ | ✓ | done | waiting-on-deps | — |
| 18 | [13 Cleanup: quoted closes, open questions and agent guardrails](specs/13-cleanup-closes-and-guardrails.md) | F14, F15, F29, F31 (open questions from 11/12), Q3, Q7, Q8 (agent guardrails), leftovers of 11 and 12 | 07, 11, 12 | high | standard | ✓ | ✓ | done | waiting-on-deps | The owner applies script patches 02 and 03 in the docs task, and 04 after pytest-randomly lands |
| 19 | [14 Design conformance: every screen built to its design](specs/14-design-conformance.md) | F33–F35 (screens built to D00–D09), A11, A12, W15; design-system foundation, all screens, backend fields the designs need | 05, 13, D00–D09 | high | standard | ✓ | ✓ | planned | waiting-on-deps | — |
| 20 | [15 Next-year plan preview](specs/15-next-year-preview.md) | F23, F27, F35 (next Withdrawal year shown before 1 January) | 10, 14 | high | standard | ✓ | | planned | ready-to-grill | — |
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
  D00 --> D01 & D02
  D02 --> D03 & D04 & D05 & D06 & D09
  D05 --> D07
  D04 --> D08
  D01 & D02 --> 01
  D03 --> 02
  D04 --> 03
  D05 --> 04
  D06 --> 05
  D07 --> 06 & 07
  D08 --> 08 & 09
  D09 --> 10 & 11
```

## Cross-cutting rules every app spec carries

So they aren't repeated in full in each spec:

- **F34:** desktop browser only.
- **F35:** every screen showing targets or plans carries the "estimates, not investment advice" notice.
- **F36:** every page usable in under 1 s.
- **F4 / S3:** every new endpoint requires a session, and the API test that checks every endpoint covers it.
- **Designs:** UI is built to the approved design spec (D00–D09) linked from the spec's dependencies. A deviation found during the build goes into the plan's decision log (W15).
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
| Which exact DEGIRO and IBKR export formats? | Functionality PRD | 05 grill: DEGIRO Transactions + Account statement, IBKR Flex Query CSV |
| Default valuation scaling for the withdrawal plan (F25)? | Functionality PRD | 10 grill: by portfolio label, ×1.5 / ×0.75 / ×0, editable |
| A year-end summary screen beyond F29? | Functionality PRD | 11 grill: no separate screen |
| Merge queue as a script or a long-running process? | Agentic workflow PRD | 00d grill |
| Dashboard warning when the last backup is older than N days? | Stack PRD | Leftover. Not in any spec yet. |
| Tailscale or public host with TLS when deployed? | Stack PRD | 99, when unparked |
