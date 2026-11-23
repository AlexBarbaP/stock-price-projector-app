# Plan: 05 Broker CSV import

**Spec:** [docs/specs/05-broker-csv-import.md](../../specs/05-broker-csv-import.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Anonymiser for the owner, and the whole import flow (session, matching, duplicates, all-or-nothing confirm) through the API with a fake parser | 1800 |
| M2 | Import screen, the three broker parsers against the owner's anonymised samples, and the sample imports end to end | 1580 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | anonymiser | Export anonymiser the owner runs on real exports | — | standard | | | 250 | M1 |
| 02 | import-session | Import session: upload, format detection, preview, cancel, expiry | — | standard | | ✓ | 600 | M1 |
| 03 | product-matching | Match products to Symbols and remember the choices | 02 | standard | | ✓ | 450 | M1 |
| 04 | duplicates-confirm | Skip duplicates and confirm all-or-nothing with one `TransactionsImported` event | 03 | complex | | | 500 | M1 |
| 05 | import-screen | Import screen: the five-step stepper | 04 | standard | ✓ | | 700 | M2 |
| 06 | degiro-transactions-parser | DEGIRO Transactions parser | 01, 02 | standard | | | 300 | M2 |
| 07 | degiro-account-parser | DEGIRO Account statement parser | 06 | standard | | | 250 | M2 |
| 08 | ibkr-flex-parser | IBKR Flex Query CSV parser | 01, 02 | standard | | | 300 | M2 |
| 09 | sample-imports | Each anonymised sample imported end to end with hand-typed totals | 04, 06, 07, 08 | standard | | | 30 | M2 |

Table rules (machine-read): `ID` two digits, not `00` (docs task) or `99` (closing task); a blocker is in the same or an earlier milestone; `Slug` matches `[a-z0-9][a-z0-9-]*` (the task stack name is `<spec-id>-<ID>-<Slug>`); `Blocked by` is `—` or comma-separated IDs; `Complexity` is `standard` or `complex`; `UI` and `Schema` are `✓` or empty; `Lines` is the estimated changed lines without tests, generated code and docs; `Milestone` names a row of the Milestones table. Tickets are `issues/<ID>-<Slug>.md`.

## Samples and hard stops

Tickets 06, 07 and 08 need the owner's anonymised samples, made with ticket 01's anonymiser (Grill Decision 2). Each one starts by checking its fixtures folder under `backend/tests/portfolio/fixtures/broker_exports/`. When the sample is missing, the implementer raises a hard stop and stops:

`python3 scripts/backlog_check.py raise 05 <NN> --question "Please run backend/tools/anonymise_export.py on your <format> export and put the checked output in backend/tests/portfolio/fixtures/broker_exports/<folder>/ (or give its path outside private/)."`

Only that task and ticket 09 wait. Everything else uses a fake parser and synthetic fixtures. No agent reads `private/`.

## Shared contract for tickets 02–09

- Module `portfolio`. The import lives in `app.portfolio` (domain `Import` aggregate, application use cases, adapters). Ports: `BrokerStatementParser` (outbound: `detect(content) -> bool`, `parse(content) -> ParseResult` with `rows`, `ignored`, `errors`; each row error and ignored row carries a line number and reason), `ImportRepository`, `ProductMappingRepository`, `SymbolLookup` (adapter over Market Data's published interface), Clock and the ID generator.
- Parsed row: kind (buy, sell, fee, dividend), trade date, product (broker product name, ISIN, broker exchange code, trade currency; empty for an account-level fee), quantity, price, amount, fees (decimal Money, parsed straight from text, never through float), the fingerprint (Grill Decision 6) and the source (`DEGIRO import` or `IBKR import`).
- Format names: `degiro-transactions`, `degiro-account`, `ibkr-flex`. The format detector asks every registered parser and fails with "unrecognised format" when none or more than one claims the file.
- HTTP (all under `/api/v1`, all need a session, problem details for every error):

| Method and path | Does |
| --- | --- |
| `POST /imports` | Body `{filename, content}` (≤ 5 MB). Detects the format, parses, matches, flags duplicates; returns the import preview (201). Unrecognised format → 422 `unrecognised-format`, nothing stored. |
| `GET /imports/{id}` | The preview: format, rows with status (`new`, `duplicate`), ignored rows, row errors, products with match state (`matched`, `ambiguous`, `missing`, `non-eur`) and candidates, counts, `can_confirm` and the reasons it can't. Expired → 410 `import-expired`. |
| `PUT /imports/{id}/products/{product_key}` | Body `{symbol_id}`: set a match and save the product mapping. |
| `POST /imports/{id}/confirm` | Writes every new row in one unit of work and returns the count written and skipped. Refused (409) with the reasons while `can_confirm` is false or a ledger invariant fails. |
| `DELETE /imports/{id}` | Cancel: deletes the import; nothing else changes. |

## Contracts with other specs

**Consumed**

- Spec 01: the session dependency every endpoint uses; the app shell's Import navigation entry, where the screen goes.
- Spec 02: the `EventPublisher` port and `portfolio`'s outbox (one unit of work writes the transactions and the outbox row).
- Spec 03 (`marketdata` published application interface, `app.marketdata.application.api`): a lookup of tracked Symbols by ISIN, batched (SymbolId, ISIN, exchange, ticker, name, currency) — `find_symbols_by_isins`, which 03 does not publish (it has `symbol_summaries` by ID only), so ticket 03 adds it to `MarketdataApi`. The exchange identifiers Market Data stores (each parser maps broker codes to them). The frontend Symbol search-and-add flow (`GET /symbols/search`, `POST /symbols`) reused inside the match step.
- Spec 04 (`portfolio`): `Transaction` with source `degiro_import` / `ibkr_import` (shown as "DEGIRO import" / "IBKR import") and an external reference; the unique index on (source, external reference); the `SymbolLedger` and `AccountLedger` aggregates, their same-date order and their record rule (never below zero); account-level fees with no Symbol; dividends amount-only; the holdings query (`GET /holdings`) used to check sample totals; the Wallet screen route linked from the success state.

**Published**

- `TransactionsImported` in `app.portfolio.application.api`: `import_id`, `source`, `transactions: [{transaction_id, type, symbol_id, trade_date, quantity}]`, one per confirm (Grill Decision 7). Consumed by spec 07's Taxation projection; whichever of 05 and 07 lands second adds that handler (Grill Decision 16).
- The import endpoints above and their generated client functions.
- `backend/tools/anonymise_export.py` (owner tool, not part of the app).

## Coverage

| Spec acceptance criterion | Tickets |
| --- | --- |
| DEGIRO and IBKR exports in each agreed format import correctly; holdings match hand-typed totals | 06, 07, 08, 09 |
| Unrecognised format rejected as a whole, nothing stored | 02, 06, 07, 08 |
| Unreadable rows listed with line number and reason; can't confirm | 02, 04, 06, 07, 08 |
| Matching by ISIN + exchange; ambiguous and missing ask; non-EUR refused | 03, 05 |
| Product choices remembered and reused | 03 |
| Overlapping export skips imported rows; same file twice adds nothing | 04, 09 |
| Confirm writes all rows in one transaction with the right source; failure leaves the wallet unchanged | 04 |
| Wallet figures reflect the import right after confirm | 04, 05 |
| Cancel stores nothing; uploaded file deleted when the session ends | 02, 05 |
| Real exports gitignored; every fixture passes the fake-identifier check | 01, 06, 07, 08 |
| Every endpoint requires a session | 02, 03, 04 |

## Decisions recorded at planning

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-23 | plan | Where does the anonymiser live? | Outside the repo; `backend/tools/`; `scripts/` | `backend/tools/anonymise_export.py` | Owner asked for a repo tool that isn't packaged into the app; `backend/tools/` is outside `src/app`, already linted and typed, and `scripts/` is edit-protected. |
| 2026-11-23 | plan | How do parsers wait for samples without holding the spec? | Hold the spec; build parsers last behind hard stops | Parsers in M2, each raising its own hard stop | The session, matching, confirm and screen need no real sample (Grill Decision 15). |
| 2026-11-23 | plan | Is ticket 04 a schema task? | Yes; no | No | Spec 04 already stores the external reference with a unique index; if it doesn't, ticket 04 raises a hard stop rather than changing 04's table silently. |

## Decision log

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
