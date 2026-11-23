# Plan: 07 Box 3 tax estimate

**Spec:** [docs/specs/07-box3-tax-estimate.md](../../specs/07-box3-tax-estimate.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Taxation backend: holdings projection from Portfolio events, Box 3 rates per year with the fiscal partner, the estimate through the API | 1250 |
| M2 | Taxation section in Settings and the Box 3 view | 800 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | holdings-projection | Taxation holdings projection from Portfolio transaction events | — | standard | | ✓ | 450 | M1 |
| 02 | box3-rates | Box 3 rates per year, with fiscal partner and owner's allocation | — | standard | | ✓ | 350 | M1 |
| 03 | box3-estimate | Box 3 estimate for a year: value on 1 January, breakdown, household tax and owner's share | 01, 02 | complex | | | 450 | M1 |
| 04 | box3-settings-section | Taxation section in Settings: rates table per year | 02 | standard | ✓ | | 350 | M2 |
| 05 | box3-view | Box 3 view reached from the Wallet | 03, 04 | standard | ✓ | | 450 | M2 |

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
