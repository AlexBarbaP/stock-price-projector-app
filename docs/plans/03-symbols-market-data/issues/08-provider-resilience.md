# 08: Retries, circuit breaker, daily budget, stored-data fallback

**Spec:** docs/specs/03-symbols-market-data.md (Grill Decisions override the body)
**Plan:** docs/plans/03-symbols-market-data/plan.md ("Shared contract for tickets 01–12" is binding)

**What to build:** Resilience inside the Yahoo adapter (no new dependency): at most 3 attempts with exponential backoff and full jitter (1 s base, 30 s cap; sleep and randomness injected so tests are instant and seeded), a circuit breaker (opens after 5 consecutive failures, half-open after 15 minutes, Clock-driven, state in memory), and the daily request budget (500 calls per Europe/Amsterdam day, configuration value) persisted in a new `request_budget` table behind the `RequestBudget` port. An open breaker or an exhausted budget raises `ProviderUnavailableError` without a call; the use cases fall back to stored data and publish `ProviderUnavailable` (once per opening, once per day for the budget).

**Blocked by:** 03, 06, 07

**Status:** open

- [ ] Unit tests: retry count and backoff bounds with seeded jitter; breaker opens after 5 failures, rejects calls while open, half-opens after 15 minutes and closes on success; budget refuses call 501 and resets the next day.
- [ ] Budget exhaustion during the daily job and during a quote refresh falls back to stored data with its age; the job run records the Symbols as failed; `ProviderUnavailable` is published once.
- [ ] The budget counter survives a restart (real Postgres) and increments atomically.
- [ ] Adapter tests on cassettes still pass with resilience on (recorded responses never trigger retries).
- [ ] The domain doesn't know about retries, breakers or budgets (architecture tests pass).
- [ ] Doc-writer: ADR "Provider resilience: retries, breaker and budget" with the parameters; manual note on what the owner sees when the provider is unavailable.
