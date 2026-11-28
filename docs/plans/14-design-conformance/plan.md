# Plan: 14 Design conformance — every screen built to its design

**Spec:** [docs/specs/14-design-conformance.md](../../specs/14-design-conformance.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-28.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Design-system foundation (tokens, fonts, formats, shared components, chart theme, shell, design reference) and the first backend fields | 2950 |
| M2 | Taxation and withdrawal-plan fields; Login, Notifications, Settings and Dashboard rebuilt | 2650 |
| M3 | Portfolio and plan-history/longevity fields; Symbols, Symbol valuation and Wallet rebuilt | 2350 |
| M4 | Performance, Box 3, Import and the Withdrawal plan rebuilt | 2350 |
| cleanup | Run-time tasks added during the build | 0 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | tokens-fonts-formats | Design reference files, tokens, fonts, formats, raw-palette rule, screenshot script | — | standard | ✓ | | 600 | M1 |
| 02 | shared-components | One shared component per design-system component | 01 | complex | ✓ | | 1400 | M1 |
| 03 | shell-chart-theme | Shell (sidebar, icons, active entry, footer, favicon, content column) and the chart theme | 02 | standard | ✓ | | 400 | M1 |
| 04 | notifications-marketdata-api | Notification reference and settings link, password minimum, venue name, symbols by name, first trading date | — | standard | | ✓ | 250 | M1 |
| 05 | valuation-api | Weights share, per-model label, high-target ratio, target-source note, required samples, defaults and reset, Monte Carlo weight as entered | — | standard | | | 300 | M1 |
| 06 | taxation-api | Box 3 ISIN, deemed return, "1 Jan not reached", delete rates, next year, years without rates | — | standard | | | 200 | M2 |
| 07 | withdrawal-plan-api | Plan and month fields, recorded sales via portfolio, sale labels from the snapshot, scaling defaults and reset | — | complex | | ✓ | 650 | M2 |
| 08 | login-notifications-screens | Login, Register and Notifications rebuilt | 03, 04 | standard | ✓ | | 450 | M2 |
| 09 | settings-screen | Settings rebuilt (all sections) | 03, 05, 06, 07 | complex | ✓ | | 900 | M2 |
| 10 | dashboard-screen | Dashboard rebuilt (five tiles, first-run, loading, stale) | 03, 07 | standard | ✓ | | 450 | M2 |
| 11 | portfolio-api | Carried-forward performance points and the import fields | — | complex | | ✓ | 400 | M3 |
| 12 | plan-history-longevity-api | Plan history detail, one snapshot by id, longevity percentiles and assumptions | 07 | complex | | | 450 | M3 |
| 13 | symbols-screens | Symbols and the Symbol page header and states rebuilt | 03, 04 | standard | ✓ | | 400 | M3 |
| 14 | symbol-valuation-screen | Symbol valuation area rebuilt | 13, 05 | complex | ✓ | | 700 | M3 |
| 15 | wallet-screen | Wallet tables, filters, transaction sheet and delete dialog rebuilt | 03 | complex | ✓ | | 700 | M3 |
| 16 | performance-box3-screens | Performance section and Box 3 estimate rebuilt | 15, 06, 11 | standard | ✓ | | 450 | M4 |
| 17 | import-screen | Import flow rebuilt | 03, 11 | complex | ✓ | | 750 | M4 |
| 18 | withdrawal-plan-screen | Withdrawal plan header, progress, "Why" card, month table and plan history rebuilt | 03, 07, 12 | complex | ✓ | | 700 | M4 |
| 19 | withdrawal-outcomes-record-sale | Plan outcomes, Record sale sheet, sale recorded and the empty plan states | 18, 15 | standard | ✓ | | 450 | M4 |

Table rules (machine-read) are those of the 00e plan.

## Why the spec's seven tasks became nineteen

The spec allows a split when a task cannot fit one implementer's context. Each screen group's audit report is 300 to 800 lines and its backend gaps touch several modules, so each of the spec's seven groups is split along two lines:

- **Backend fields** go into their own non-UI tasks (04–07, 11, 12). They run beside the UI task in flight (W9 allows one UI task and three in flight), and each screen task starts with its fields already in `openapi.json` and the generated client.
- **Large screen groups** are split where the audit reports split: Dashboard / Settings; Symbols / Symbol valuation; Wallet / Performance and Box 3; Withdrawal plan page / outcomes and Record sale. The foundation is split into tokens and formats, shared components, and shell and chart theme.

UI tasks still run one after another, as the spec intends.

## Inputs every task uses

- **Audit reports:** `audit/` in this folder (`00-design-system.md` … `10-withdrawal-plan.md`) and `audit/decisions.md`. Each ticket names the report and the finding IDs it closes. Line numbers predate specs 05 and 13 landing; re-read the code before applying a finding.
- **Design reference:** `docs/designs/` after ticket 01 lands: `docs/designs/source/<design>/` (artboard `*.dc.html`, `tokens.css`, component `bundle.css`, `canvas.json`) and `docs/designs/images/<design>--<Artboard>.png`. Ticket 01 copies them from the owner's audit run state in the main checkout, `.backlog/design-audit/design-source/` and `.backlog/design-audit/designs/`.
- **Screenshot script** (ticket 01): captures every screen and state at 1440px from a throwaway stack with fake data. The reviewer of each screen task runs it and compares the task's screens with `docs/designs/images/`, finding by finding.

## Dropped findings (owner decisions; `audit/decisions.md`)

Dropped, and each ticket repeats the ones in its report: SH-14, SH-17, DB-33, ST-42 (two decimals instead), ST-51, SY-29, SY-32, VA-70V, VA-72V, NT-25 (only for "Price update failed, using stored data"), BX-11, BX-24, IM-31, IM-49, IM-71V, WP-43 (backend part), WP-44. Dropped by G8 (no pagers or totals; "Load more" stays): WA-23, WA-36 (range text and page count; its styling still applies), WA-60, and the page-count and range parts of the Notifications "Pagination" finding. A finding that is partly dropped is styled to the design system for what remains.

## Contracts

- **Formats** (ticket 01, `lib/format.ts` stays the only place numbers become text): `formatSignedMoney` gives "+€ 412,00" and "−€ 412,00" (U+2212); `formatMoney` gives "€ 412,00"; `formatPrice` keeps up to 4 decimals (ADR 0004); `formatShares` gives no trailing zeros ("200", "12,5"); `formatPercent(value, decimals)`; `formatMultiplier` gives two decimals ("1,50"); `formatRate` gives two decimals; non-EUR amounts carry the currency code; `formatDate`, `formatDateTime` ("21 nov, 18:35") and `formatRelative` as the designs write them. Existing callers move to these names in ticket 01; later tickets use nothing else.
- **Tokens** (ticket 01): every token in `docs/designs/source/design-system/tokens.json` is a CSS variable and a Tailwind theme colour with the design's name (for example `bg-sidebar`, `text-gain`, `bg-status-warning-subtle`, `text-model-<id>`). The raw-palette rule (no `bg-red-500`-style classes or hex colours in `src/features/**`) is part of `pnpm run lint`.
- **Shared components** (ticket 02, `src/components/ui/` for primitives and `src/components/` for app components): the list in the spec's "Shared components". Each has a component test. Later tickets use them and add no hand-rolled equivalent; a missing variant is added to the shared component in the same task.
- **Chart theme** (ticket 03): one ECharts theme registered once; charts pick it by name and take model colours from the model tokens.
- **Backend fields:** additive only, nullable or defaulted, behind the session, in `openapi.json` and the generated client in the same task. Field names follow the audit's "Proposed" names unless the glossary has a term; new terms go into `docs/GLOSSARY.md` first.
- **Withdrawal ↔ portfolio** (ticket 07): withdrawal reads a month's recorded sales through portfolio's published interface (`application/api`): symbol, shares, fill price, net proceeds, trade date, transaction id. No cross-schema query.
- **Notifications:** no new notification kind. Ticket 04 changes a title and adds a link target and a reference; the duplicate rules of spec 12 are unchanged.

## Non-functional criteria and their tests

| Criterion | Test (ticket) |
| --- | --- |
| A11 thin frontend: derived values come from the API | Reviewer check per screen task; page tests assert the API value is shown verbatim, with no arithmetic in the component (each screen ticket) |
| A12 code-first API | `make codegen-check` in `make check` (each backend ticket) |
| No raw palette classes or hex colours in feature code | Lint rule with a planted-violation test (01) |
| Tabular numerals in every table and figure | Shared Table and KpiTile tests assert the tabular-numeral class (02) |
| Fonts self-hosted, no external font host | Test that the built CSS references only bundled font files (01) |
| N+1 detector stays on | Existing autouse fixture; new list fields batch their reads (04–07, 11, 12) |
| W15 states with no design listed | Each UI ticket adds a decision-log row per undrawn state it builds (08–10, 13–19) |

## Decision log

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-28 | 00 | Split the spec's seven tasks? | Seven as written; split by context size | Nineteen tasks | Each group's report and backend gaps exceed one implementer's context; backend tasks run in parallel with the one UI task |
