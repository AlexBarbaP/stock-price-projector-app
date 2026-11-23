# 09: Notifications for price update failures and provider outages

**Spec:** docs/specs/03-symbols-market-data.md (Grill Decisions override the body)
**Plan:** docs/plans/03-symbols-market-data/plan.md ("Shared contract for tickets 01–12" is binding)

**What to build:** Two handlers in `notifications` (registered as `Subscription`s with 02's dispatcher, which owns the inbox, so the handlers hold no deduplication code): `PriceUpdateFailed` → a "Price update failed — using stored data" notification naming the Symbols (through `MarketdataApi.symbol_summaries`, one call) and the data date, linking to the Symbols page or the Symbol; `ProviderUnavailable` → "Market data unavailable" with the reason and when it's retried. Notification text never contains prices or amounts.

**Blocked by:** 07, 08

**Status:** open

- [ ] Event-flow test (real Postgres): a failed daily run creates exactly one notification; redelivering the event creates no duplicate.
- [ ] A failed backfill creates a notification linking to that Symbol.
- [ ] `ProviderUnavailable` for an open breaker and for an exhausted budget each create one notification with the right reason.
- [ ] Handlers import `marketdata` only through `app.marketdata.application.api` (import-linter).
- [ ] Doc-writer: context map shows `marketdata` publishing `PriceUpdateFailed` / `ProviderUnavailable` to `notifications`; manual lists the new notification kinds.
