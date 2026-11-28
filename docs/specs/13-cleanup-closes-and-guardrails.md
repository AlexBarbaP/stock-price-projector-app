---
id: "13"
title: Cleanup — quoted closes, open questions and agent guardrails
depends_on: ["07", "11", "12"]
prd_refs: [F14, F15, F29, F31, A7, Q3, Q7, Q8]
modules: [marketdata, portfolio, taxation, withdrawal, valuation, notifications, platform]
---
# 13 — Cleanup: quoted closes, open questions and agent guardrails

> Grilled on 2026-11-28; see Grill Decisions.

## Problem Statement

Specs 11 and 12 closed with four product questions open, 21 non-blocking leftovers, and a retro listing the agent-setup gaps that caused the most rework.

The product questions affect numbers the owner relies on:

- Box 3, the withdrawal baseline and past Portfolio value use Adjusted closes. A later split would make the baseline show about +900%. Distributing ETFs look lower than they were quoted, and a past year's Box 3 value moves after the year has ended.
- Box 3 has no stated rule for how far back the "1 January" price may come from.
- The good-news limit-price alert wears the red "actionable" frame.
- A non-EUR close gives a 500 error in the baseline, and Box 3 silently counts a non-EUR close as EUR.

Several small defects remain:

- One test passes or fails depending on test order.
- The compute pool is never shut down.
- Month names depend on the locale.
- Two daily-chain behaviours are undocumented.

The agent setup keeps letting through the same mistakes: hand-rolled money parsing in the frontend, tests that pass without exercising their path, and context-map drift.

## Solution

One cleanup spec in three milestones. The guardrails come first, so the later tasks are built under them.

- **M1, guardrails and docs.**
  - An ESLint ban on hand-rolled number parsing in feature code.
  - A mutation-check entry in implementer reports, which the reviewer enforces.
  - An architecture test that keeps the context map's edges equal to the real event subscriptions.
  - pytest-randomly installed but off by default, with the gate switching it on and recording the seed.
  - Small agent and plan-skill rules.
  - The owner's script patches, documented.
  - The remaining doc drift fixed, and the setup prerequisites marked done.
- **M2, closes and correctness.**
  - Marketdata stores Quoted closes beside Adjusted closes (ADR 0055) and re-fetches them for existing Symbols on its own.
  - Box 3, the baseline and past Portfolio value use Quoted closes.
  - Box 3 looks back at most 7 days from 1 January.
  - A non-EUR close is a clear 422 problem in both Box 3 and the baseline.
  - The test-order leak, the compute-pool shutdown and the locale-dependent month names are fixed.
  - The two daily-chain limits are documented.
- **M3, tidy-ups and polish.**
  - Backend tidy-ups in withdrawal and the settings-rerun paths.
  - The limit-price alert gets a positive frame.
  - The snapshot refresh after a sale polls instead of waiting a fixed 2 s.
  - Baseline tables get captions.

## User Stories

1. As the owner, I want Box 3 to value my holdings at the price quoted on the last trading day before 1 January, so that the figure matches what my broker statement showed.
2. As the owner, I want a past year's Box 3 value to stay the same after later distributions or splits, so that a filed figure never silently changes.
3. As the owner, I want Box 3 to look back at most 7 days for that price, so that a long-stale price is never used as the 1 January value.
4. As the owner, I want a Symbol with no price on 1 January or in the 7 days before it to show as "price missing", so that I know the estimate is incomplete.
5. As the owner, I want the withdrawal baseline to sell at the prices quoted at the time, so that a later split doesn't make my real sales look terrible.
6. As the owner, I want past days of my Portfolio value to use the quoted prices, so that history shows what my holdings were really worth.
7. As the owner, I want performance not to count a dividend twice, so that my return figures are right.
8. As the owner, I want quoted prices filled in for my existing Symbols automatically after the upgrade, so that I don't have to run anything.
9. As the owner, I want Box 3, the baseline and Portfolio value to show a missing price rather than an adjusted one while that fill is still running, so that two kinds of price are never mixed.
10. As the owner, I want valuations, projections, accuracy, longevity and limit prices unchanged, so that the models keep working on total-return prices.
11. As the owner, I want a clear error instead of a crash when a listing is quoted in a currency other than EUR, so that I understand why there is no baseline or Box 3 figure.
12. As the owner, I want the limit-price alert framed as good news, so that it doesn't look like a problem.
13. As the owner, I want the snapshot list to update as soon as a new snapshot exists after I record a sale, rather than after a fixed delay, so that the screen is current without waiting.
14. As the owner, I want each per-year baseline table to have a visible caption, so that screen readers and I both see which year it is.
15. As the owner, I want month names in notifications always in English, so that a machine locale change doesn't alter them.
16. As the owner, I want the app to stop its compute workers cleanly on shutdown, so that a restart leaves no stray threads.
17. As the owner, I want the manual to say that a dead-lettered daily price event leaves yesterday's labels until the next run, so that I know what the dead-letter notification means for labels.
18. As the owner, I want the manual to say that a late catch-up day skips its plan when a newer snapshot already exists, so that a missing day in plan history isn't a surprise.
19. As the owner, I want the build to stop agents parsing money by hand in the frontend, so that the Dutch decimal-comma bug can't return.
20. As the owner, I want every new guard or bug-fix test to come with proof that it fails when the code is broken, so that hollow tests stop landing.
21. As the owner, I want the context map checked against the real subscriptions, so that the documentation can't drift from the code.
22. As the owner, I want the gate to run the backend tests in a random order with a recorded seed, so that order-dependent tests are caught and can be replayed.
23. As the owner, I want my script patches recorded in the ADRs and in CLAUDE.md, so that the merge-tree pre-check, the squash trailer and the random gate order are documented where agents read them.
24. As the owner, I want the setup prerequisites in the backlog marked done, so that the backlog shows the real state.

## Implementation Decisions

**Quoted closes (ADR 0055)**

1. **Storage.**
   - Marketdata's daily price row gains a nullable Quoted close at price precision (4 dp).
   - The provider adapter reads both closes from the daily response. Pence listings are divided by 100 for both, as today.
   - Writing a day sets both closes.
   - An additive migration adds the column. No existing data is rewritten or dropped.
2. **Published interface.**
   - New functions return Quoted-close series, single and batched, with the same shape and currency semantics as the adjusted ones. A day without a Quoted close is left out of the series.
   - The existing adjusted functions keep their names and behaviour.
   - The price-history stamp is unchanged.
3. **Re-fetch.**
   - At start, the backfill machinery finds Symbols that have stored days without a Quoted close and re-fetches their history, filling the Quoted closes.
   - It is idempotent and is reported the way a backfill is.
   - It uses only the existing provider host, with no new host or dependency.
4. **Readers.**
   - **Box 3** reads Quoted closes for the 1 January value. Its window shrinks from 31 days to **1 January and the 7 days before it**.
   - **The withdrawal baseline** reads Quoted closes for First trading-day closes.
   - **Portfolio value** uses Quoted closes for past days. Today still uses the Latest price, and the Latest price keeps comparing the Quote with the last Adjusted close.
   - Everything else keeps Adjusted closes: valuation, projections, the accuracy check, longevity, the combined value series and the limit-price check.
5. **No fallback.** If a day has no Quoted close, those readers treat it as missing: Box 3 shows Price missing, the baseline flags the month as missing, and Portfolio value lists the Symbol as missing.

**Currency**

6. **The baseline** returns an RFC 9457 problem (422, `type` `currency-not-supported`) naming the Symbol and its currency instead of a 500. The test that pins the 500 changes to pin the 422.
7. **Box 3** refuses a non-EUR close with the same 422 problem, instead of counting it as EUR.

**Correctness**

8. **The test-order leak.** The month-amount tests in the daily-chain plan-month alert pass or fail depending on whether the withdrawal tests ran first. The root cause is found and fixed in the code or fixtures, never by pinning the order. A test proves the fix by running the two in the failing order.
9. **The compute executor** shuts its worker pool down in the app lifespan on stop.
10. **Plan-month notifications** use fixed English month names, not the locale's.
11. **Two documented limits.**
    - A dead-lettered daily price event leaves yesterday's valuation labels until the next daily run. The manual says so; no code changes.
    - A late catch-up day whose date is before a newer user-triggered snapshot skips its plan. The manual says so. The plan recalculation reads the latest plan date only when the not-before-latest rule applies.

**Tidy-ups (M3)**

12. **Withdrawal.**
    - The price-history stamp becomes a typed value in the application layer instead of a string built in the adapter. The cache-key meaning stays in the application.
    - The longevity projector protocol moves to the application's outbound ports.
    - The unused `LifetimeSnapshot.restore` is removed.
    - The owner's-today helper moves to a shared place in the withdrawal application layer instead of being imported from another use case.
13. **Settings-rerun nits** (the spec 12 review list, items N1 to N5):
    - comments fixed;
    - a test proving the batched rerun used the last save;
    - the chain-step `is_latest` and correlation fields correct on a settings rerun;
    - the duplicated metric fields merged.
14. **Daily-chain test nits.**
    - The whole-chain test asserts the limit equals the real high target.
    - The label-change test's misleading comment is fixed, and its UPDATE gets a Symbol filter.

**Frontend**

15. **Notifications.**
    - A notification kind gets a frame tone as well as an icon tone.
    - The limit-price kind uses a positive (green) frame while unread.
    - Errors keep the red frame.
    - Other kinds keep the plain card.
16. **Snapshot refresh after a sale.**
    - Replaces the fixed 2 s follow-up.
    - Polls the lifetime-snapshot list about once a second until the newest snapshot changes, stopping after 10 s.
    - The poll stops on unmount.
17. **Baseline tables** use a visible `<caption>` with the year instead of `aria-label`.

**Guardrails (M1)**

18. **ESLint.**
    - In feature code, `parseFloat`, `.replace(",", ".")` and `Number(` are banned. The message points to the shared parsers.
    - Money and decimals go through the existing decimal-input parser. Years and intervals go through a new integer-input parser in the shared lib.
    - The two hand-rolled valuation inputs and the year and interval inputs are converted.
19. **Mutation check.**
    - The implementer agent's report has a "Mutation check" section: for each new test, the code that was broken and how the test failed.
    - The reviewer blocks when a new guard or bug-fix test has no entry. Other tests without an entry are non-blocking.
20. **Context-map test.**
    - An architecture test parses the mermaid edges in the context map and compares the cross-module (publisher, event, subscriber) triples with the real `subscribe` and `subscribe_many` calls.
    - Self-subscriptions are excluded.
    - The diagram's abbreviated event names are expanded by an explicit table in the test.
    - Dead-letter edges are matched as the publisher-to-notifications edge.
21. **Random order.**
    - pytest-randomly becomes a backend dev dependency, approved by the owner in this grill.
    - It is off by default through the pytest options.
    - The owner's gate patch switches it on at `make gate` with a recorded seed.
22. **Agent rules.**
    - The implementer always uses `git -C <literal path>`, never `cd` or shell variables.
    - Reviewers grep the ADR folder before claiming no ADR covers something.
23. **Plan skill.**
    - A shared "what stops a duplicate" section for any notification a spec adds.
    - A measured test for every non-functional criterion.
24. **Owner patches** (`scripts/` and the Makefile are guarded):
    - The owner applies the merge-tree pre-check in `make ready` and the squashed-docs rule in the role check, each with its tests, in the spec 13 docs task.
    - The build skill's squash step adds the `Merge-round: squash` trailer.
    - The gate random-order patch is applied by the owner after the pytest-randomly task lands.
    - ADR 0008, ADR 0015 and ADR 0007, and the CLAUDE.md `make ready` and `make gate` rows, record them.
    - The cross-spec adapter-overlap warning was dropped.
25. **Doc drift.**
    - Spec 11's Hypothesis line says the euros-sold property is exact.
    - The daily-chain manual is checked against the catch-up wording.
    - The backlog's prerequisites P2 to P4 are marked Done.

## Testing Decisions

- A good test drives behaviour through the highest existing seam and asserts what the owner sees: API responses, page output, lint results. It doesn't assert internals. Every new guard or fix comes with a mutation-check entry (decision 19).
- **Backend API tests through the test client** (existing seam):
  - Box 3 with a quoted close on 31 December, with none within 7 days (Price missing), and with a non-EUR close (422).
  - The baseline with a split after the sale year (no distortion) and with a non-EUR close (422).
  - Portfolio value history on past days using quoted closes.
  - Prior art: the Box 3 estimate API tests and the baseline API tests.
- **Marketdata provider and backfill** with recorded provider cassettes. The existing daily-history cassette already holds both closes. Tests cover the re-fetch filling Quoted closes for a Symbol with only adjusted rows, and running it twice changing nothing.
- **Architecture tests:** the context-map edge test, which plants a missing and an extra edge in a copy to prove it fails.
- **Frontend page tests (Testing Library):**
  - the notifications frame per kind;
  - the snapshot polling stopping when a new snapshot appears, with fake timers;
  - baseline captions.
- **ESLint:** a lint fixture file proves each banned form is reported.
- **Order leak:** a test runs the withdrawal and plan-month-alert tests in the failing order.
- **Compute shutdown:** a lifespan test shows the pool is shut down after stop.

## Acceptance Criteria

- [ ] Box 3's value on 1 January uses the last Quoted close on 1 January or in the 7 days before it. With none, it shows Price missing.
- [ ] The baseline's First trading-day closes and past days of Portfolio value use Quoted closes. A missing Quoted close is a missing price, never an Adjusted one.
- [ ] Existing Symbols get Quoted closes from a re-fetch at start. Running it again changes nothing.
- [ ] Valuation, projections, the accuracy check, longevity and the limit-price check still read Adjusted closes, and their tests are unchanged.
- [ ] A non-EUR close gives a 422 `currency-not-supported` problem in both Box 3 and the baseline.
- [ ] The limit-price notification has a positive frame. Error kinds keep the red one.
- [ ] After a sale, the snapshot list updates when the new snapshot appears, polling for at most 10 s.
- [ ] Baseline year tables have captions.
- [ ] The plan-month alert tests pass in either order relative to the withdrawal tests. The compute pool shuts down on stop. Month names are fixed English.
- [ ] The manual documents the dead-letter label limit and the late catch-up skip.
- [ ] The tidy-ups in decisions 12 to 14 are done.
- [ ] ESLint rejects the banned parsing forms in feature code, and none remain.
- [ ] The implementer and reviewer agent files carry the mutation-check and git rules. The reviewer file carries the ADR-grep rule. The plan skill carries the duplicate-stop and measured-test rules.
- [ ] The context-map edge test passes on the real tree and fails on a planted drift.
- [ ] pytest-randomly is installed and off by default. After the owner's gate patch, `make gate` runs in random order and the report records the seed.
- [ ] The owner patches 02 and 03 have landed, and the ADRs and CLAUDE.md describe them. P2 to P4 are Done.

## Out of Scope

- Converting USD or other currencies; the app stays EUR-only.
- Re-adjusting stored Adjusted closes after a later split, which is the known stale-cache limit.
- A "Touches" column in the plan format, and the cross-spec adapter-overlap warning.
- Spec 99 deployment hardening.
- Any leftover not named here.

## Grill Decisions

Grilled with the owner on 2026-11-28 (product questions from the spec 11 and 12 end-of-spec reports):

1. Box 3 and the baseline use Quoted closes, and Marketdata stores them as well (Q1).
2. The storage is a nullable column beside the Adjusted close plus a re-fetch, not a separate table (ADR 0055).
3. Portfolio value history also switches to Quoted closes. The limit-price check does not.
4. With no Quoted close the price is missing, never filled from the Adjusted close.
5. The re-fetch runs automatically at start through the backfill machinery.
6. Box 3 uses the last close before 1 January (Q2), at most 7 days back.
7. The limit-price alert gets a positive (green) frame (Q3).
8. A non-EUR baseline listing gives a clear 422 problem (Q4). Box 3 does the same instead of counting the close as EUR.
9. A dead-lettered DailyPricesUpdated leaves stale labels; this is documented, not fixed.
10. A late catch-up skip is kept and documented, and the latest plan date is read only when it is needed.
11. The ESLint ban covers parseFloat, the comma replace and `Number(`, with a new integer-input parser for years and intervals.
12. The mutation check covers guards and fixes only. The reviewer blocks on those.
13. pytest-randomly is approved as a dev dependency: off by default, on at the gate.
14. Owner patches 02 (merge-tree pre-check in `make ready`) and 03 (squashed-docs trailer) are applied in the docs task. Patch 04 (random gate order) is applied after the dependency lands. Patch 01 (overlap warning) is dropped.
15. The spec has one milestone order, M1 guardrails, M2 closes and correctness, M3 tidy-ups and polish, and is built unattended.
16. Only the existing test seams are used.

## Further Notes

- Most doc-drift items from the spec 11 and 12 leftovers were already fixed by those specs' close tasks. Only the spec 11 exactness wording and the manual check remain (decision 25).
- The owner's patches and their README are kept outside the repo until the owner applies them.
- After spec 13, every spec in the backlog is done or parked.
