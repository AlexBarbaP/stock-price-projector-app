# Glossary

The ubiquitous language. Code, tests and docs use these terms exactly as written. Seeded from the key concepts of the functionality and architecture PRDs; each spec's grill adds its own terms. If you need a new domain term, add it here first.

## Domain terms

| Term | Meaning |
| --- | --- |
| Account | The single owner login of the app, in the `identity` context. It holds an identifier, a normalised identifier, the password hash (never the password) and a created-at time. At most one exists; once registered, registration is closed. |
| Identifier | The e-mail or username that names the Account: 3 to 254 characters, no spaces. Stored trimmed with its case kept for display; compared case-insensitively through its normalised (trimmed, case-folded) form. |
| Session | A server-side record that the owner is logged in, in the `identity` context. It holds a token hash (SHA-256 of the opaque token in the `spp_session` cookie; the token itself is never stored), the Account ID, a created-at time and a last-seen-at time. It is idle-expired: rejected and deleted when more than 30 minutes have passed since it was last seen, and each authenticated request touches it. Every login creates a fresh Session; logout deletes it. |
| Password policy | The password rule: at least 12 and at most 1,024 characters, no composition rules. |
| Symbol | One exchange listing of an ETF that the owner added: ISIN + exchange + ticker, EUR only. The same ETF on two exchanges counts as two symbols. It carries a Backfill state. A listing that trades in another currency cannot be added ("Only EUR listings can be added"). |
| Listing | One security on one exchange as the market-data provider reports it: ISIN, exchange, ticker, name and currency. Adding a Symbol re-resolves its Listing at the provider; a Listing becomes a Symbol only when it is added. |
| Backfill state | Where a Symbol's price-history download stands: `pending` (just added, nothing fetched), `backfilling`, `complete` or `failed`. |
| Price history | The daily adjusted closing prices stored for one Symbol, one per trading day, at 4 decimal places, in the `marketdata` context. It is read as two parallel arrays (dates, closes) sorted by date. |
| Backfill | Loading a Symbol's full Price history from its first trading day. The Symbol's Backfill state moves `pending` -> `backfilling` -> `complete` (it then records its first trading date and finish time), or `failed` (a `PriceUpdateFailed` event with scope `backfill` is published). Running it again stores no duplicate days. It stores bars only up to the newest due Trading day (the same bound as the daily price job); the bar of a day not yet due is left to the daily job. |
| Quote | A delayed price for one Symbol with the time it refers to (`as_of`) and the time it was fetched (`fetched_at`, stamped by the Clock). One is stored per Symbol, in the `marketdata` context, and replaced on each refresh. Removing the Symbol deletes it. |
| Latest price | The newer of a Symbol's stored Quote and its last adjusted close, with its `source` (`quote` or `close`) and Data age. A close counts as of its Session close (17:30 Europe/Amsterdam on its day), so a Quote taken earlier that day loses; a tie goes to the Quote. None when the Symbol has neither. |
| Session close | 17:30 Europe/Amsterdam, the close of the Xetra, Euronext and Borsa Italiana sessions. A stored close counts as of this time on its day when it is compared with a Quote and when its Data age is computed. |
| Data age | How old a Latest price is: the Clock's now minus its `as_of`, never negative. Shown in whole seconds (`data_age_seconds`). |
| Market data settings | The owner's two market-data options: the minimum quote interval (1 to 1440 minutes, default 15; minutes that must pass before a Symbol's Quote is fetched again) and the daily job time (`HH:MM` in Europe/Amsterdam, default 18:30). One set for the whole app. |
| Analysis period | The stretch of past prices the models learn from: a preset (6M, 1Y, 3Y, 5Y, 10Y, Max) or custom dates. A shorter period follows recent moves more closely. |
| Sell window | How soon the owner wants to sell, in weeks, months or years, counted from today. Targets are projected to the end of the window. |
| Target prices | Low / fair / high price at the end of the sell window. **High** is the suggested limit sell price. |
| Valuation score | -100 (very cheap) to +100 (very expensive) for the selected period. It maps to the three labels (overpriced, on price, underpriced) through editable thresholds. |
| Target source | Where the suggested targets and score come from: a **consensus** (weighted average of the models) or one **default model**. Chosen in settings. |
| Yearly target | The amount the owner wants to withdraw in a calendar year. It is soft: missing it is allowed. |

## Architecture terms

| Term | Meaning |
| --- | --- |
| Bounded context | A part of the domain with its own model and language. Here, one module. |
| Module | One bounded context in code: domain, application and adapters, with a published interface. |
| Port | An interface the application defines: inbound (use cases it offers) or outbound (things it needs, such as a repository or the market-data provider). |
| Adapter | Code that connects a port to the outside world: HTTP, scheduler, database, CSV parser, market-data API. |
| Shared kernel | The few value objects every module may use (A9): Money, Currency, ISIN, SymbolId, DateRange and the Clock port. |
| Domain event | A fact a module publishes after a change, named `<module>.<EventName>` (for example `events.EventDeadLettered`). It is a frozen Pydantic model with an event ID, an occurred-at time and a payload of IDs and enums only, never secrets. Other modules react to it; the publisher does not know who. |
| Outbox | The `outbox` table in a module's own schema. Publishing a Domain event inserts a row in the same database transaction as the aggregate change: the row exists if the change commits and not if it rolls back. Delivery to subscribers is a separate step. |
| Dead letter | A delivery of a Domain event to one handler that failed on its fifth attempt. The dispatcher marks it `dead` in the publisher's `outbox_delivery` and publishes `events.EventDeadLettered` to the same outbox in the same transaction. A dead delivery is not retried again. |
| Notification | An in-app message the `notifications` module raises from a Domain event. It has a kind, a severity, a title, a message, an optional link, a source event ID, an occurrence count and a read-at time. Raising it twice for the same source event does nothing. A Notification is never deleted by being read; `read_at` is set once and never cleared. |
| Notification kind | The closed set of reasons a Notification exists (`NotificationKind`): `event_dead_lettered`, `unexpected_error`, `price_update_failed` (a daily job or Backfill could not store prices; the Notification names the Symbols, counting removed ones as "N removed Symbol(s)", and the stored data's date, or the failure date when that is unknown) and `provider_unavailable` (the market data provider refuses calls: its circuit breaker opened or the daily request budget ran out; it says when calls resume, in Europe/Amsterdam time). A spec that raises a new kind adds it to the set. |
| Fingerprint | A short hash of an unexpected error's exception class and the module and function where it was raised inside the app, never its message. Repeats of the same fault share one, so they count as occurrences on one Notification instead of raising many. |
| Occurrence | One more time the same fault happened. A Notification's occurrence count grows when an unexpected error with the same Fingerprint is reported within an hour of the Notification being raised. |
| Reference ID | The request's correlation ID (for a failing background job, its job run ID), shown in the 500 problem body (`reference_id`) and in the `unexpected_error` Notification, so the owner can match them to a log line. |
| Severity | How serious a Notification is (`Severity`): `info`, `warning` or `error`. A Dead letter raises an `error`. |
| Link screen | The screen a Notification points to (`LinkScreen`: `symbol`, `symbols`, `withdrawal_plan`, `wallet`, `import`, `settings`), with an optional ID of the thing to show. The frontend maps each screen to a route. `symbols` is the Symbols list, used when a failure names several Symbols or a removed one. A Notification with no link has none; the Dead letter one has none. |
| Gate | An automated check that blocks a commit, task or milestone when it fails. |
| Suppression | An inline exemption from one check, with a comment giving the reason (Q14). |
| Job run | One run of the daily price job for one Trading day, kept in `marketdata.job_run`, unique per job and Trading day. It records `succeeded` or `failed`, the Symbols updated and failed, and the provider calls used, never prices. A succeeded Job run is never replaced; a failed one is replaced by its retry. |
| Trading day | A weekday in Europe/Amsterdam. Public holidays are not modelled: a Trading day with no bar from the provider is skipped, not failed. |
| Trading calendar | The pure `TradingCalendar` that says which Trading days are due: the weekdays after the last succeeded Job run up to the newest one whose job time has passed, oldest first. |
| Catch-up | Running the daily price job for every due Trading day missed since the last succeeded Job run, oldest first. The first run makes one history request per Symbol; `DailyPricesUpdated` has `is_latest` true only for the newest day. |
| Transaction | One entry in the wallet's history (`Transaction`): a `buy`, `sell`, `fee` or `dividend` on a trade date, in EUR. Buys and sells carry a Symbol, a quantity, a price and fees; their amount is quantity x price rounded to the cent. A dividend (Symbol required) and a fee (Symbol optional) carry an amount only and no separate fees. Its source is `degiro_import`, `ibkr_import` or `manual`; only imports carry an external reference. Editing keeps the ID and the type. |
| Ledger | The aggregate that owns Transactions and checks them as a whole. A Symbol ledger (`SymbolLedger`) holds one Symbol's Transactions and never lets shares go below zero on any date. The Account ledger (`AccountLedger`) holds fees without a Symbol and has no holding rule. A refused command changes nothing. |
| Holding | One Symbol's position derived from its Symbol ledger (`Holding`): shares, Average cost, Cost basis, Realized gain, dividends and Fees paid. Never stored; unrounded in the domain, rounded when shown (ADR 0004). |
| Average cost | Cost basis divided by shares held (`average_cost`); zero when no shares are held. |
| Cost basis | What the shares still held cost: the sum of quantity x price of buys, less the average cost of each share sold (`cost_basis`). Fees are not in it. A sell to zero clears it, so the next buy starts a fresh average. |
| Realized gain | The sum over sells of proceeds (quantity x price) minus the cost basis removed by the sell (`realized_gain`). Fees are not in it. |
| Fees paid | The total of trade fees on buys and sells plus fee Transactions (`fees_paid`). Kept apart from the Cost basis and the Realized gain. |
| Current value | What a Holding's shares are worth at the Latest price: shares x price (`current_value`). Empty when a held Symbol has no price yet; a closed position (zero shares) is worth zero. |
| Unrealized gain | Current value minus Cost basis (`unrealized_gain`), before fees, and its percentage of the Cost basis (`unrealized_gain_pct`, empty when the basis is zero). Empty when there is no Current value. |
| Holding valuation | The pure domain service `HoldingValuation` that values Holdings at their Latest prices and totals them: sums over all Holdings, Fees paid including fees without a Symbol, `prices_as_of` (the oldest price among held Symbols) and `incomplete` (a held Symbol has no price, so the totals cover only the priced ones). |
| Cash flow | One Transaction as money moving in or out, in EUR (`CashFlow`, from `PortfolioApi.cash_flows`): `gross_amount` (quantity x price, or the amount of a dividend or fee), `fees` and a signed `net_amount`: buy -(gross + fees), sell +(gross - fees), dividend +amount, fee -amount. Read-only; nothing is stored. |
| Import | One broker CSV upload walking through upload, preview, match, skip duplicates and confirm (`Import`, in `portfolio`). It holds the detected format, the Parsed rows, Ignored rows and Row errors, their counts, a created-at and an Import expiry. Only the parsed rows are stored, never the raw file. It cannot be confirmed (`can_confirm` false, with reasons) while any Row error exists, while a Product is unmatched, or while a Product is non-EUR. Cancelling deletes it. |
| Parsed row | One line of the export that a parser turned into a wallet transaction (`ParsedRow`): kind (buy, sell, fee, dividend), trade date, product, quantity, price, amount, fees, source and a fingerprint. Amounts are Decimal Money, never floats. |
| Product | A security as a broker export names it: broker product name, ISIN, broker exchange code and trade currency (`ImportProduct`). It is matched to a tracked Symbol as `matched`, `ambiguous` (the owner must choose among the candidates: several, or a single one on another or unknown exchange), `missing` (none) or `non-eur` (not traded in EUR, which blocks confirm). |
| Product mapping | A remembered choice (`ProductMapping`): source + ISIN + broker exchange code to a Symbol. Saved when the owner sets a match, not only at confirm, and reused by every later import. |
| Ignored row | A line of a supported format that is not a wallet transaction (a deposit, cash sweep, FX conversion, interest, withholding tax, or an Account-statement row whose fees come from the Transactions file). It is listed in the preview with its reason and counted, and does not block confirm. |
| Row error | A line the parser could not read (unknown column, bad number, unknown transaction kind, missing required field), with its line number and reason. Parsing is strict: any Row error blocks confirm. |
| Import expiry | An unconfirmed Import lives 24 hours from its creation (Clock port). Expired imports are purged when a new Import is created; reading or cancelling an expired one answers 410 `import-expired`. |
