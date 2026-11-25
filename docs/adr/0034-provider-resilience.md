# 0034. Provider resilience: retries, breaker and budget

- **Status:** accepted
- **Date:** 2026-11-24

## Context

Yahoo Finance has no official API and rate limits without warning ([ADR 0031](0031-yahoo-finance-adapter-and-recorded-responses.md)). Spec 03 (Grill Decision 10, ticket 08) needs the app to keep working on stored data when the provider fails, to stay inside the provider's limits, and to tell the owner once, not on every refused call. The domain must not know any of this (acceptance criterion 5).

## Decision

**Where it lives.** `Resilience` (`app/marketdata/adapters/outbound/resilience.py`) wraps every provider round trip. Every port method of `YahooMarketDataProvider`, `search` and `resolve` included, goes through it. The domain and use cases see only `ProviderUnavailableError` and the stored-data fallback.

**Retries.** A call makes up to 3 attempts. Only `ProviderUnavailableError` (timeout, connection failure, rate limit) is retried; a `ProviderError` means the provider answered and is raised at once. Backoff is exponential (base 1 s, cap 30 s) with full jitter. Sleep and randomness are injected, so tests are instant and seeded.

**Circuit breaker.** The breaker counts a call that failed all its attempts, not each attempt. Five consecutive failed calls open it for 15 minutes; calls are then refused without touching the provider. After the cool-down one trial call is admitted (half-open); its success closes the breaker, its failure re-opens it. Every opening or closing bumps a generation. A failure or success from a call admitted in an older generation is ignored, and only the trial may re-open or close the breaker or free the trial slot. All state changes happen synchronously before any `await`, so concurrent calls cannot split them. Breaker state is in memory and starts closed after a restart.

**Daily request budget.** A persistent counter (`marketdata.request_budget`, migration `0006`, behind the `RequestBudget` port and `SqlRequestBudget`) limits provider calls per Europe/Amsterdam calendar day. The limit is the setting `marketdata_daily_request_budget` (environment `MARKETDATA_DAILY_REQUEST_BUDGET`, default 500, must be above 0). Taking a call is one atomic upsert, so the count survives a restart and concurrent callers cannot overspend. When the day's budget is spent, calls are refused with `ProviderUnavailableError(reason="budget_exhausted")`.

**What the budget counts.** Every provider round trip, retries included, spends one call. This departs from the wording of Grill Decision 2 (one call per port method). Reason: the limit protects against Yahoo's limits, which count requests on the wire, so counting retries errs on the safe side. The cost is that a bad day of retries uses the budget faster than the port-method count suggests.

**Announcement.** `Resilience` itself publishes `marketdata.ProviderUnavailable` (`reason` `circuit_open` or `budget_exhausted`, `until`) through the `ProviderNotices` port, implemented by `OutboxProviderNotices`, which writes the module's outbox in its own transaction and wakes the dispatcher. It does so once per breaker opening and once per budget day. Publishing in the resilience layer, not in the use cases, means a search or an add-Symbol that opens the breaker announces too, whatever caller sees the error. Which opening or day has been announced is kept in memory, so a restart may announce once more.

**Lost announcement.** The state change is final before the publish. If the outbox write fails, the error is logged (reason only) and swallowed so the provider error and the fallback still reach the caller, and that opening's or day's announcement is lost: it is not retried. We accepted this over breaking the fallback path on a database hiccup.

**Stored-data fallback.** When a call ends in `ProviderUnavailableError`, quote refreshes return the stored quote or last close marked stale with its age, and the daily job records the Symbols as failed in its job run (`PriceUpdateFailed`). Search and add-Symbol have no stored data and answer 503.

## Consequences

- The app stays usable offline from stored data and stays inside the provider's limits, at the cost of a budget that may run out on a retry-heavy day.
- Several app instances would each have their own breaker (a single owner's laptop runs one); the budget counter is shared through the database.
- A composition root that builds `YahooMarketDataProvider` without `Resilience` notices and budget gets neither announcements nor a daily limit; `create_production_app` wires both. This is not enforced by a test (review round 2, R2-N1 and R2-N2).
- The `notifications` module subscribes to `ProviderUnavailable` (and to `PriceUpdateFailed`) and raises a warning Notification for each (task 03-18 tidied the handlers).
- Changing the retry count, backoff, threshold or cool-down means changing `ResilienceConfig`; they are not settings.

## Update (2026-11-25)

Task 03-16 tightened the code; the decision above stands, with these corrections.

- **One announcement per outage.** `ProviderUnavailable` is announced on the closed-to-open transition only (and once per budget day). A failed half-open trial re-opens the breaker silently, so a long outage does not raise a notification every 15 minutes. This replaces "once per breaker opening".
- **A `ProviderError` only frees the trial slot.** The provider answered but that says nothing about its health, so a `ProviderError` neither closes a half-open breaker nor resets the failure count. It frees the trial slot so the next call may try.
- **Typed reason.** The reason is the `UnavailableReason` enum (`CIRCUIT_OPEN = "circuit_open"`, `BUDGET_EXHAUSTED = "budget_exhausted"`) in `application/errors.py`, replacing the string constants. The event still carries the string value.
- **Port shape.** `ProviderNotices.unavailable(reason, until)` takes the reason and the retry time. `Resilience` decides when to announce (from `ProviderUnavailableError.announce`); the port no longer inspects the error.
- **Wiring is required.** `Resilience` requires `budget` and `notices`; they are no longer optional, so a composition root cannot build it without announcements or a daily limit. This replaces the Consequences bullet saying the wiring is not enforced. The fake provider stays a plain provider outside `Resilience`.
- **What one budget call is.** One budget call is one provider operation through `Resilience` (one wrapped yfinance call, retries included), not literally one HTTP request. An ISIN lookup can make up to 3 HTTP requests (Yahoo quote summary, Business Insider, then a Yahoo search) and still spends one call. A name search with the cap of 20 results can spend up to 41 of the 500 daily calls (1 + 2 x 20), so about 12 such searches use a default day. The spec allows the cap of 20, so we accept this.
- **Pence listings.** Listings quoted in pence (GBp, ZAc) are mapped to the major currency and their prices are divided by 100; mapping the currency alone would leave prices 100 times too high. `resolve` trusts a client ISIN it cannot confirm, because the lookup is unreliable for many European tickers, and refuses a confirmed mismatch with `ListingMismatchError`.

## Update (2026-11-25, budget wording)

The earlier Update wrongly said one budget call is one operation "retries included". The code (`resilience.py`) spends one budget call per attempt, so every retry spends another. A name search with the cap of 20 results costs up to 41 calls without retries and up to 123 with every retry (3 attempts each). The sentence "retries included" in the first paragraph of "What the budget counts" was right; the "What one budget call is" bullet above is corrected by this note. The manual page is fixed to match.
