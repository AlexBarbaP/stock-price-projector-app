# Glossary

The ubiquitous language. Code, tests and docs use these terms exactly as written. Seeded from the key concepts of the functionality and architecture PRDs; each spec's grill adds its own terms. If you need a new domain term, add it here first.

## Domain terms

| Term | Meaning |
| --- | --- |
| Account | The single owner login of the app, in the `identity` context. It holds an identifier, a normalised identifier, the password hash (never the password) and a created-at time. At most one exists; once registered, registration is closed. |
| Identifier | The e-mail or username that names the Account: 3 to 254 characters, no spaces. Stored trimmed with its case kept for display; compared case-insensitively through its normalised (trimmed, case-folded) form. |
| Session | A server-side record that the owner is logged in, in the `identity` context. It holds a token hash (SHA-256 of the opaque token in the `spp_session` cookie; the token itself is never stored), the Account ID, a created-at time and a last-seen-at time. It is idle-expired: rejected and deleted when more than 30 minutes have passed since it was last seen, and each authenticated request touches it. Every login creates a fresh Session; logout deletes it. |
| Password policy | The password rule: at least 12 and at most 1,024 characters, no composition rules. |
| Symbol | One exchange listing of an ETF: ISIN + exchange + ticker. The same ETF on two exchanges counts as two symbols. |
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
| Gate | An automated check that blocks a commit, task or milestone when it fails. |
| Suppression | An inline exemption from one check, with a comment giving the reason (Q14). |
