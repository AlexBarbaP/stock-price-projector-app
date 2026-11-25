# Plan: 07 Box 3 tax estimate

**Spec:** [docs/specs/07-box3-tax-estimate.md](../../specs/07-box3-tax-estimate.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Taxation backend: holdings projection from Portfolio events, Box 3 rates per year with the fiscal partner, the estimate through the API | 1250 |
| M2 | Taxation section in Settings and the Box 3 view | 800 |
| cleanup | Run-time tasks added during the build | 0 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | holdings-projection | Taxation holdings projection from Portfolio transaction events | — | standard | | ✓ | 450 | M1 |
| 02 | box3-rates | Box 3 rates per year, with fiscal partner and owner's allocation | — | standard | | ✓ | 350 | M1 |
| 03 | box3-estimate | Box 3 estimate for a year: value on 1 January, breakdown, household tax and owner's share | 01, 02 | complex | | | 450 | M1 |
| 04 | box3-settings-section | Taxation section in Settings: rates table per year | 02 | standard | ✓ | | 350 | M2 |
| 05 | box3-view | Box 3 view reached from the Wallet | 03, 04 | standard | ✓ | | 450 | M2 |
| 06 | subscription-catch-up | New subscriptions catch up on events already dispatched | — | complex |  |  | 200 | M1 |
| 07 | estimate-names-first-year | Box 3 estimate carries Symbol names and the first year | — | standard |  |  | 80 | M1 |
| 08 | taxation-backend-tidy | Taxation backend tidy | — | standard |  |  | 150 | cleanup |
| 09 | catch-up-tests | Dispatcher catch-up hardening and tests | — | standard |  |  | 60 | cleanup |
| 10 | box3-frontend-tidy | Settings rates and Box 3 view frontend tidy | — | standard | ✓ |  | 120 | cleanup |
| 11 | box3-e2e | Box 3 e2e journey | 10 | standard | ✓ |  | 60 | cleanup |

Table rules (machine-read): `ID` two digits, not `00` (docs task) or `99` (closing task); a blocker is in the same or an earlier milestone; `Slug` matches `[a-z0-9][a-z0-9-]*` (the task stack name is `<spec-id>-<ID>-<Slug>`); `Blocked by` is `—` or comma-separated IDs; `Complexity` is `standard` or `complex`; `UI` and `Schema` are `✓` or empty; `Lines` is the estimated changed lines without tests, generated code and docs; `Milestone` names a row of the Milestones table. Tickets are `issues/<ID>-<Slug>.md`.

## The Box 3 rule (Grill Decision 3, proposed — owner to confirm at plan review)

Per year: deemed return `r`, allowance per person `A`, rate `t`, fiscal partner `p` (yes/no), owner's allocation `s` (0–1; 1 without a partner, default 0.5 with one).

- household allowance = `A × (2 if p else 1)`
- base = `max(0, value on 1 January − household allowance)`
- household tax = `base × r × t`
- owner's share = `base × s × r × t`

Money rounds to 2 dp at the boundary only. Worked examples: Grill Decision 12.

## Contracts with other specs

**Consumed**

- Spec 01: the session dependency; the Settings shell (sections) and the Wallet route, where the "Box 3 estimate" link goes (D05 header slot).
- Spec 02: the in-process dispatcher's handler registration, the outbox delivery, and the inbox template (processed event IDs in Taxation's schema, same transaction as the effect).
- Spec 04 (`app.portfolio.application.api`): `TransactionRecorded` and `TransactionDeleted` carrying the transaction snapshot (ID, type, Symbol, trade date, quantity, price, amount, fees, source), and `TransactionEdited` carrying before and after snapshots (spec 04 Grill Decision 9). Edits keep type and Symbol (spec 04 Grill Decision 8). Also the holdings function, used only in ticket 03's property test.
- Spec 05: `TransactionsImported` (`import_id`, `source`, `transactions: [{transaction_id, type, symbol_id, trade_date, quantity}]`). Whichever of 05 and 07 lands second adds the handler.
- Spec 03 (`MarketdataApi` in `app.marketdata.application.api`): `adjusted_close_series_batch(symbol_ids, period: DateRange)`, called once with the 31 days up to and including 1 January; each Symbol's last point is the price used (Grill Decision 8).

**Published**

- No events. HTTP: `GET /api/v1/box3/estimates/{year}`, `GET /api/v1/box3/rates`, `PUT /api/v1/box3/rates/{year}`.

## Coverage

| Spec acceptance criterion | Tickets |
| --- | --- |
| For a year: value on 1 January, per-symbol breakdown, rates used, estimated tax, marked as an estimate | 03, 05 |
| Price used is the last close on or before 1 January | 03, 05 |
| Deemed return, allowance and rate editable per year; invalid values refused | 02, 04 |
| A year without rates says so and shows no tax | 03, 05 |
| The estimate changes after a transaction before that 1 January is recorded, edited, deleted or imported | 01, 03 |
| Taxation reads no other module's schema; architecture tests pass | 01, 02, 03 |
| Hand-worked examples match exactly; the base-to-holdings property test passes | 03 |
| Every endpoint requires a session | 02, 03 |

## Decisions recorded at planning

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-23 | plan | Design deviation: D07's breakdown column "Price on first trading day" | Keep the design label; label the rule | "Last close on or before 1 Jan" | Grill Decision 5: the value uses the last close on or before 1 January; the design label is wrong. Ticket 05 uses the correct label. |
| 2026-11-23 | plan | Design deviation: fiscal partner and owner's allocation are not in D02's Taxation settings table or D07's calculation card | Re-design first; build with added fields | Build with added fields | The owner chose to model the partner split (Grill Decision 3). Ticket 04 adds "Fiscal partner" and "Your allocation %" columns to the D02 table; ticket 05 adds a "× 2 (fiscal partner)" allowance line, the household tax and "Your share (s %)" to the D07 card, in the design's style. |
| 2026-11-23 | plan | Per-day projection or per-transaction movements? | Per Symbol per day; per transaction | Per-transaction holding movements | Edits and deletes replace one row, replay is a no-op, and shares on any date are a sum (Grill Decision 6). |
| 2026-11-23 | plan | Seeded rates | Seed; owner enters | Owner enters in Settings | Owner decision; nothing seeded from memory (Grill Decision 1). |

## Decision log

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-25 | 01 | How does an edit that is no longer a buy or sell remove its movement without losing event ordering? | Delete the row; zero the row keeping last_event_id | Zero shares_change and keep last_event_id (only if a row exists) | Deleting would let an older late event re-insert; tombstone would wrongly block later edits. |
| 2026-11-25 | 01 | Seam (b) tests: in-memory fake or real database? | Fake repository; real Postgres via the subscriptions' handlers | Real Postgres through the handlers; the dispatcher already owns the inbox (ON CONFLICT DO NOTHING in the same transaction), and the strict last_event_id rule makes redelivery a no-op too | One suite covers seams b and d without duplicating the ordering logic in a fake. |
| 2026-11-25 | 01 | TransactionsImported exists; handle it here? | Handle here; leave to spec 05 | Handled here with subscribe_many, one INSERT .. ON CONFLICT statement for all movements | It is in app.portfolio.application.api on main. |
| 2026-11-25 | 02 | Request and response shape for rates; list pagination; where the year limit lives | fractions 0-1 vs percent; paginated vs bounded list; Clock in command vs domain | Fractions 0-1 as decimals; bounded list {items} (one row per year, per ticket); Box3Rates.define takes latest_year from the command's Clock; year errors are 422 on path.year | Matches the ticket and plan contract; domain stays free of the clock. |
| 2026-11-25 | 02 | Year ceiling 'next year' (Grill Decision 10 marked as a proposal awaiting the owner) | keep next year \| other | keep next year | Owner asked to take recommended options automatically; the spec's proposal is the recommendation |
| 2026-11-25 | 03 | Value on 1 January when a held Symbol's price is missing | Sum of priced Symbols; null value | Sum of priced Symbols, the line has null price/date/value, no_tax_reason price_missing, no tax figures | Matches the glossary's Portfolio value (a Symbol with no price adds nothing and is listed as missing); Grill Decision 8 only forbids the tax |
| 2026-11-25 | 03 | Which reason when a year has no rates and a price is missing | One reason, no_rates first; a list of reasons | One no_tax_reason; no_rates wins | Missing prices stay visible per line; the screen leads with No Box 3 rates for <year> yet (Grill Decision 1) |
| 2026-11-25 | 03 | Where the estimate rounds | In the query result; in the HTTP response | In the query (money 2 dp, price 4 dp, shares 6 dp), the domain stays unrounded | Same as the performance query; seam (a) can assert the hand-worked cents |
| 2026-11-25 | 03 | How the response marks the estimate, and the year check | is_estimate field; header only | is_estimate: true (Literal) on the response; year 2000..next year reuses the rates' year rule (require_year), 422 on path.year | Grill Decision 10 range; the generated client gets a typed marker |
| 2026-11-25 | 07 | Where does first_year live: in the estimate response or a small endpoint? | first_year field on GET /box3/estimates/{year}; dedicated endpoint | field on the estimate response | The Box 3 view already fetches the estimate; one request, one extra min() query, no new route. Nullable int, required in the schema. |
| 2026-11-25 | 06 | How does the dispatcher tell a new subscription that must catch up from an existing one? | (a) a subscription with no outbox_delivery rows in a publisher's schema; (b) anti-join gap-fill of every dispatched event without a delivery, for all subscriptions, on each start; (c) a new per-schema subscription registry table seeded by migration | (a), per (publisher, handler), checked on each dispatcher's first pass | Expansion gives every current subscription a delivery, so no history means it did not exist while that publisher's events were dispatched. (b) would also redeliver old events to existing subscriptions that started late (marketdata backfill, notifications), breaking 'existing subscriptions unaffected'. (c) needs additive migrations in four schemas and a seed to avoid replaying everything to existing handlers. (a) needs no migration. |
| 2026-11-25 | 06 | How is catch-up batched and where does it run? | (a) one INSERT ... SELECT per publisher (outbox joined to a VALUES list of new handlers and their event types, ON CONFLICT DO NOTHING) in the dispatcher's first run_once; (b) chunked inserts with a cursor; (c) a blocking start-up step in the lifespan | (a) | Two statements per publisher whatever the backlog, atomic, so a crash leaves either no history (retried next start) or the full backlog queued. It runs in the background dispatcher task, so start-up is not blocked; the queued deliveries drain through the normal 100-per-pass collect in outbox order, and the inbox plus handler idempotency guard duplicates. Logged as events.subscription_caught_up with handler and event count only. |
| 2026-11-25 | 06 | How does catch-up stay correct if outbox purging is ever added? | (a) a source scan test that fails on any DELETE/TRUNCATE/delete() of an outbox table, with the dispatcher docstring stating the reliance; (b) a purge watermark table now | (a) | No purge exists today; a tripwire (tests/events/test_outbox_retention.py) forces whoever adds one to record what it removed and make catch-up refuse or report the gap, without building unused machinery. |
| 2026-11-25 | 06 | Partial-history gap: ask the owner to query their database, or make catch-up robust now? | owner checks DB \| opt-in catch_up flag filling missing deliveries for Taxation only | opt-in catch_up flag filling missing deliveries for Taxation only | Correct whatever state the owner's DB is in; agents may not read DB credentials; also prevents notifications replaying old alerts (06-r1 N2); safe in any order under ADR 0039 |
| 2026-11-25 | 06 | Should the retention guard (06-r1 N3) also forbid inbox deletes? | (a) outbox and outbox_delivery only; (b) also inbox | (a) | The dispatcher legitimately deletes the inbox rows of failed handler calls in the same transaction; catch-up depends on outbox and outbox_delivery rows only. The guard pattern matches table lists in TRUNCATE, not prose, to avoid false positives. |
| 2026-11-25 | 04 | How does the Taxation table edit rows, and what does the allocation field prefill? | Per-row Save with blank allocation (API default) \| Whole-table save \| Prefill 50 in UI | Per-row Save; allocation left blank with a partner so the API applies its 0.5 default; percentages converted by decimal-point shift on text | Matches PUT per year, keeps defaults in the API, avoids float rounding |
| 2026-11-25 | 05 | Box 3 view without a fiscal partner: show household tax and owner's share, or one row? | two rows \| one 'Estimated tax' row | one 'Estimated tax' row | Without a partner the two figures are equal; partner lines appear only with a partner |
| 2026-11-25 | 05 | Box 3 year picker range | first_year..current year \| other | first_year..current year, always including the selected year; current year when first_year is null | first_year comes from the API (07-07) |
| 2026-11-25 | 05 | Re-review after the 05-r1 fix round? | round 2 review \| skip | skip | Both blocking fixes are small and each has a new test (no-rates plus missing price; exact 0.123456 → 12,3456%); full make check green; owner prefers lean checks |
| 2026-11-25 | 05 | M2 gate ran with an uncommitted DashboardPage.tsx layout change in the main checkout (not made by any task) | rerun without it \| accept | accept | Layout-only wrapper; left untouched for the owner to keep or discard; the committed main has no dependency on it |
| 2026-11-25 | 09 | Should catch-up's per-publisher filter also accept events.EventDeadLettered? | prefix only\|prefix plus EventDeadLettered | prefix plus EventDeadLettered | The dispatcher publishes dead letters into the outbox of the module the dead delivery came from |
| 2026-11-25 | 08 | Box 3 rates scale on PUT/GET | echo sent scale\|fixed 6 dp fractions, 2 dp allowance | fixed 6 dp fractions, 2 dp allowance | Round-trips identically; domain refuses extra places so Postgres never rounds silently |
| 2026-11-25 | 08 | Symbol for a non-trade marker row without a Symbol | nullable column migration\|nil UUID | nil UUID | No schema change |
| 2026-11-25 | 10 | How to show the Settings allowance and percentages with the D00 decimal comma, and handle a duplicate year | grouped thousands; comma decimal without grouping; block duplicate year vs overwrite | Comma decimal, no thousands grouping (input accepts comma or point); Add year on an existing year shows an inline error and does not send | Grouping would make typed input ambiguous; refusing avoids a silent overwrite and a stale row |
| 2026-11-25 | 11 | The fake provider only returned 30 days of history, so no price existed on 1 January for the Box 3 journey | extend fake history to every weekday from from_day; seed prices another way | extend fake history from from_day to today | smallest change, existing fake-provider test still holds |
| 2026-11-25 | 11 | Review round 2 after the journey-isolation fix? | round 2\|skip | skip | Lean checks: one blocking finding, fix is small and pinned by a passing gate (Playwright 4 passed); orchestrator checked the calendar edge |
| 2026-11-25 | 11 | Doc-writer for e2e and fake-provider test changes? | run\|skip | skip | No user-facing change |

## Leftovers

| What | Where | Why | Lines | Schema | Dependency |
| --- | --- | --- | --- | --- | --- |
| OWNER DECISION: a delisted or illiquid ETF with no close in the 31 days before 1 January shows 'price missing' and blocks that year's tax; Grill Decision 8 asks for this but it conflicts with user story 3. Widen the window, or fall back to the last known close with a warning? | backend/src/app/taxation/application/queries/box3_estimate.py | 03-r1 #1 | 15 |  |  |
| OWNER DECISION: Box 3 uses the adjusted close, not the quoted close, on 1 January (for distributing ETFs the adjusted close shifts with later distributions); confirm or switch | backend/src/app/taxation/, ADR 0040 | M1 N2 | 10 |  |  |
| Guard that every event type starts with its publisher schema name; _may_carry relies on it | backend/src/app/platform/events/dispatcher.py:123 | Catch-up would silently skip a misnamed event | 15 |  |  |
| Remove the SQL spy listener after the catch-up test; rename _noop helper | backend/tests/events/test_dispatcher.py:957,1025 | Listener leaks onto the shared test engine; name misleads | 6 |  |  |
| _capped refuses extra places that are only trailing zeros (0.06040000) | backend/src/app/taxation/domain/box3_rates.py:32 | Normalise before checking places | 4 |  |  |
| Tidy: require_year(self.year, self.year) reads oddly; TaxFigures could be private; test_projection_catch_up imports helper from another test module | backend/src/app/taxation/domain/box3_rates.py:58; backend/tests/taxation/test_projection_catch_up.py:33 | Readability; n4 spirit | 10 |  |  |
| Shared decimal input parser: Dutch-style '57.000' allowance is sent as 57 euros | frontend/src/features/settings/TaxationSection.tsx | Decimal-comma display makes the thousands-point mistake likely | 30 |  |  |
| Move invalidateOperations to src/lib; symbolLabel should use the generated line type | frontend/src/features/wallet/ledgerViews.ts; frontend/src/features/box3/Box3Page.tsx | Cross-feature import; hand-written type | 10 |  |  |
| Tests: Wallet link to Box 3, estimate refresh after rates save (n14) | frontend/src/features/box3/Box3Page.test.tsx | Still missing from n14 | 40 |  |  |
| Calculation card 'Value on 1 January' should mark the total incomplete when a price is missing | frontend/src/features/box3/Box3Page.tsx | Shows a partial total without saying so | 10 |  |  |
| Move shared add-Symbol and add-transaction steps of the e2e journeys into e2e/support/ | frontend/e2e/journey-xbox3.spec.ts | Copied from the Wallet journey | 40 |  |  |
| Fake provider floor (today.year-2) will drop prices for the Wallet journey's fixed 2025 dates from 2028 | backend/src/app/marketdata/adapters/outbound/fake_provider.py; frontend/e2e/journey-wallet.spec.ts | Fixed past dates age out of the fake's window | 5 |  |  |
| Stale header comment in the Box 3 journey; Wallet journey dates are Sundays | frontend/e2e/journey-xbox3.spec.ts:6 | Milestone review L1/L3 | 5 |  |  |
| Isolate e2e journeys from each other (per-journey data or user) instead of relying on the Wallet journey's final delete | frontend/e2e/ | A failing Wallet journey cascades into the Box 3 journey | 40 |  |  |
| ADR 0039: say that one invalid buy/sell in an import batch dead-letters the whole batch delivery | docs/adr/0039-*.md | Milestone review L4 | 3 |  |  |
