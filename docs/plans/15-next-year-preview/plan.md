# Plan: 15 Next-year plan preview

**Spec:** [docs/specs/15-next-year-preview.md](../../specs/15-next-year-preview.md) (Grill Decisions override the body)

Approved by the owner on 2026-12-02.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Next-year preview served by the API and shown behind a year switcher on the Withdrawal plan screen | 370 |
| cleanup | Run-time tasks added during the build | 0 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | next-year-preview-api | Next-year preview: domain function, query and `GET /withdrawal/plan/next-year` | — | standard | | | 150 | M1 |
| 02 | year-switcher | Year switcher and the Next-year preview on the Withdrawal plan screen, with the e2e journey | 01 | standard | ✓ | | 220 | M1 |
| 03 | l34-xfail-deterministic | L34 race reproduction independent of test order | — | standard |  |  | 20 | M1 |
| 04 | next-year-preview-tidy | Cleanup: Next-year preview follow-ups | — | standard | ✓ |  | 60 | cleanup |

Table rules (machine-read) are those of the 00e plan.

## Coverage

| Spec acceptance criterion | Tickets |
| --- | --- |
| Switcher with this year and next year, this year selected; this year's view unchanged | 02 |
| Years from `GET /withdrawal/years`, moving on at 1 January (Amsterdam date) | 01 (API test on 1 January), 02 |
| Twelve months at target ÷ 12, December takes the leftover cents, sum equals the target | 01 (domain and property tests), 02 (shown verbatim) |
| Target, total, settings link and valuation note; no Suggested sales, shares or limit prices | 01 (response shape), 02 |
| Prefilled from this year's target and labelled; empty state when neither year has one | 01, 02 |
| Endpoint requires a session, is in `openapi.json` and the client, stores nothing, publishes no event | 01 |
| Dashboard tiles, plan history, Baseline comparison and Longevity projection unchanged | 01 (no snapshot or outbox row), 02 (existing tests stay green) |
| F35 notice on both tabs; next-year tab loads in under 1 s | 02 (notice), 01 and 02 (timing) |
| `docs/manual/` and `code-area-map.md` describe the switcher and the preview | 01, 02 (doc-writer) |

## Contracts

- **Domain** (ticket 01): one pure function in `withdrawal.domain` builds a `NextYearPreview` from the year, that year's Yearly target (optional) and the year before's (optional). Status `ok` (own target), `prefilled` (the year before's target), `no-target` (neither; no months, no target, total zero). Months January to November are `round_money(target ÷ 12)` (ADR 0004); December is the target minus eleven times that. `total` is the sum of the months and is computed in the domain, so the UI shows it and adds nothing (A11). No clock, no I/O.
- **Query** (ticket 01): reads both years in one call through the existing `WithdrawalYearReader.get_many`; the current year comes from `owner_today` (Clock port, Amsterdam date), the preview year is that plus one. No new outbound port, no repository write, no Plan snapshot, no event.
- **API** (ticket 01): `GET /api/v1/withdrawal/plan/next-year`, session required. Response `NextYearPreviewResponse`: `year`, `status` (`ok` | `prefilled` | `no-target`), `target` (euro amount like the plan's other fields, null with `no-target`), `target_year` (null with `no-target`), `months` (twelve `{month: "YYYY-MM", amount}`, empty with `no-target`), `total`. `make codegen` diff in the same commit.
- **Frontend** (ticket 02): the switcher's two years are `current` and `years[1]` of `GET /withdrawal/years`; the selected tab lives in the route search as `view=next-year` (absent means this year). Only the next-year tab calls the new endpoint.

## Non-functional criteria and their tests

| Criterion | Test (ticket) |
| --- | --- |
| F36: next-year tab loads in under 1 s | API timing test: the endpoint answers in under 1 s against a real database with a fixed Clock (01); Playwright measures from clicking the next-year tab to twelve month rows visible, asserted under 1 s (02) |
| F35 notice on both tabs | Component test asserts the notice on each tab (02) |
| A11 thin frontend | Component test asserts the API's amounts and total are shown verbatim, with no arithmetic in the component (02) |
| A12 code-first API | `make codegen-check` in `make check` (01) |
| N+1 detector stays on | Existing autouse fixture; the query reads both years in one call (01) |
| No financial values in logs | Reviewer check; the query logs nothing new (01) |

## Decision log

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-12-02 | 00 | How many tickets? | One full slice; backend + UI; backend + UI + separate e2e | Two: backend slice, then UI slice with the e2e journey | About 370 lines in all; the UI cannot start before the generated client exists, and the e2e belongs with the screen it drives |
| 2026-12-02 | 00 | Where does the endpoint live? | Add to `http.py`; its own router file included by `http.py` | Its own router file, like `baseline_http.py` | `http.py` is already about 850 lines; a small file keeps the preview's response model and route together |
| 2026-12-02 | 00 | New outbound port for the two targets? | New reader; existing `WithdrawalYearReader.get_many` | Existing `get_many` | It already reads several years in one query (as `GetWithdrawalYear` does for the previous target) |
| 2026-12-02 | 00 | Who computes `total`? | Frontend sums the months; domain | Domain, served in the response | A11: the UI shows values, it does not add them |
| 2026-12-02 | 00 | How is the selected tab kept in the URL? | Not kept; `year=<n>`; `view=next-year` | `view=next-year`, absent means this year | Spec allows search params; a year number goes stale at 1 January, `view=next-year` keeps meaning "next year" in a bookmark |
| 2026-12-02 | 00 | Where is the F36 timing measured? | Backend only; e2e only; both | Both: API under 1 s (01) and click-to-twelve-rows under 1 s in Playwright (02) | The criterion is about the tab, which the e2e measures; the API test keeps a fast, gate-independent guard |
| 2026-12-02 | 00 | Target €0 in the preview year? | `no-target`; `ok` with twelve zeros | `ok` with twelve × €0 | The spec's domain tests list €0 → twelve × €0; a set target of zero is a choice, not a missing target |
| 2026-12-02 | 00 | Undrawn states (W15) | New design; D00 components only | D00 components only (SegmentedControl, Table, Alert, EmptyState, AdviceNotice); ticket 02 adds a row per undrawn state it builds | Spec Grill Decision 9: no D09 amendment |
| 2026-12-02 | 01 | A target of a few cents (under 0.11) makes eleven months at round_money(target/12) exceed the target, so December would be negative | Allow negative December; round the monthly amount down for such targets | Floor the monthly amount to cents when eleven rounded months would overdraw the target | The ticket's property requires every amount >= 0 and an exact sum; Hypothesis found it at 0.07. Normal targets keep round_money(target/12) |
| 2026-12-02 | 02 | How is the next-year preview laid out (W15, no drawn design)? | Own page; table in a Card; list of cards | A Card with a heading, the Yearly target line, a Table of twelve months with the total in TableFooter, a settings link button, the valuation note and the AdviceNotice | Reuses D00 table and card patterns, matches the Month by month card, and shows the API's figures without arithmetic |
| 2026-12-02 | 02 | How is the prefilled label shown (W15)? | Muted text; info Alert with action; tooltip | Info Alert reading "Using 2026's target — no target set for 2027 yet" (years from the response) with a Set 2027 target link to Withdrawal settings | A status the owner should notice and act on; Alert is the D00 pattern; the link text differs from the header and card links so each stays unambiguous |
| 2026-12-02 | 02 | How does the preview load and fail (W15)? | Spinner; skeleton card; blank | Skeleton card (role status, aria-busy) while loading and an error Alert when the request fails | Same pattern as the plan's PlanSkeleton and its error Alert |
| 2026-12-02 | 02 | Where does the switcher sit, and what does it show when years cannot load? | In the header; below the header; hide on failure | SegmentedControl labelled Plan year below the header on both tabs, options are the years from GET /withdrawal/years (current and years[1]); hidden until that call answers or if it has no second year; the next-year tab keeps the page header with its Withdrawal settings button | Plan says current and years[1] from the API, never the clock; hiding avoids guessing a year |
| 2026-12-02 | 02 | Which empty state does the next-year tab use with no-target? | Reuse the plan NoTarget text; wording for next year | Same EmptyState layout and Set yearly target button, with next-year wording ("Set a yearly withdrawal target to see 2027") | The plan's text promises ETF sales and limit prices, which the preview does not show |
| 2026-12-02 | 02 | Which e2e setup for the preview journey? | Extend journey 3; new spec | New spec journey-next-year-preview.spec.ts that sets the target through the Withdrawal settings screen | Needs no Symbol or fake provider, so it runs under any provider and stays independent of journey 3; target restored in finally |
| 2026-12-02 | 02 | Blocking finding left after review round 2 (e2e timing poll selector): fix or park? | fix in a third short round; park the task; ask the owner | fix in a third short round | One-line, test-only change; owner's standing instruction is to take the recommended option without asking |
| 2026-12-02 | 03 | How to make the L34 strict xfail independent of test order? | request the engine fixture (truncate withdrawal tables) \| make the xfail non-strict \| filter history to this test's snapshots | request the engine fixture; keep strict=True | Root cause was a sale-recorded snapshot leaked from an earlier test, not the race timing (the test already forces the handler to win the lock). A clean table is what every sibling test uses; strict stays so a real L34 fix shows up as XPASS. |
| 2026-12-02 | 04 | How do the next-year tab label and the preview card agree across the year boundary? | label from preview year once loaded; key the preview on years.current | Tab label and header year line use the preview response's year once loaded (shared query cache, no extra request) | The preview endpoint has no year parameter, so keying on years.current would not change what it returns; the response year is what the card shows. |
| 2026-12-02 | 04 | What does the month label do with an API month that is not 01-12? | silent fallback; throw | New isoMonthLongName in withdrawal/text.ts throws; the ticket asked for no silent fallback | The API contract guarantees YYYY-MM; a bad value is a bug to surface. |
| 2026-12-02 | 04 | Where does the shared _eur and time_call live, and what is the next-year header line? | various | eur in withdrawal/adapters/inbound/money.py; time_call and ATTEMPTS in tests/support/timings.py (projection_timing imports them); header line '<year> · monthly preview'; shared NoTargetState in PlanBits.tsx | Smallest shared homes next to existing users. |

## Leftovers

| What | Where | Why | Lines | Schema | Dependency |
| --- | --- | --- | --- | --- | --- |
| test_longevity_timing.py still imports time_call from tests.valuation.projection_timing (now a re-export); projection_timing docstring still says time_call lives there | backend/tests/withdrawal/test_longevity_timing.py:40-46; backend/tests/valuation/projection_timing.py:3-5 | Review 04-r1 N2 | 5 |  |  |
| Tab labels agree one way only: the this-year label follows the years list while the next-year label follows the preview's year; a fresh years list plus a preview cached from before midnight briefly shows the same year twice | frontend/src/features/withdrawal/WithdrawalPlanPage.tsx:147-148 | Milestone cleanup review S2; cosmetic, once a year | 10 |  |  |
| fonts.test.ts (real vite build) failed once under load while a gate ran; may be flaky | frontend/src/styles/fonts.test.ts | Milestone cleanup review S4; passed alone | 10 |  |  |
